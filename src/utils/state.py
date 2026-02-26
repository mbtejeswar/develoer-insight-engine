"""
State Management for Processed JIRA Tickets
Tracks processed tickets to prevent duplicate processing
"""

import json
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional, Dict, List

from utils.logger import get_logger


logger = get_logger(__name__)


class StateTracker:
    """
    Tracks processing state of JIRA tickets
    Prevents duplicate processing and maintains history
    """

    def __init__(self, state_file: Optional[Path] = None, retention_days: int = 7):
        """
        Initialize state tracker

        Args:
            state_file: Path to state JSON file
            retention_days: How many days to keep processed ticket records
        """
        self.state_file = state_file or Path("state/processed_tickets.json")
        self.retention_days = retention_days
        self.state: Dict[str, Dict] = {}

        # Create state directory if it doesn't exist
        self.state_file.parent.mkdir(parents=True, exist_ok=True)

        # Load existing state
        self._load_state()

        # Clean up old entries
        self._cleanup_old_entries()

    def _load_state(self) -> None:
        """Load state from JSON file"""
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    loaded_state = json.load(f)

                # Check if using old format (tickets at root level)
                # Old format: {"KAN-1": {...}, "KAN-2": {...}}
                # New format: {"total": 0, "tickets": {"KAN-1": {...}}}
                # Mixed format: Has 'tickets' key but also old entries at root

                # Check for old format entries at root level (non-stat, non-tickets keys)
                stat_keys = {'total', 'completed', 'failed', 'processing', 'unknown', 'tickets'}
                old_ticket_keys = [k for k in loaded_state.keys() if k not in stat_keys]

                if old_ticket_keys:
                    # Need to migrate old entries to new format
                    tickets = loaded_state.get('tickets', {})

                    # Migrate old entries
                    migrated_count = 0
                    for key in old_ticket_keys:
                        if key not in tickets:
                            tickets[key] = loaded_state[key]
                            migrated_count += 1

                    self.state = {
                        'total': loaded_state.get('total', len(tickets)),
                        'completed': loaded_state.get('completed', 0),
                        'failed': loaded_state.get('failed', 0),
                        'processing': loaded_state.get('processing', 0),
                        'unknown': loaded_state.get('unknown', 0),
                        'tickets': tickets
                    }

                    if migrated_count > 0:
                        logger.info(f"Migrated {migrated_count} tickets from old format to new format")
                        # Save the migrated state immediately
                        self._save_state()
                elif 'tickets' not in loaded_state:
                    # Pure old format (no 'tickets' key at all)
                    tickets = {}
                    for key, value in loaded_state.items():
                        if key in stat_keys - {'tickets'}:
                            # This is a stat field
                            continue
                        else:
                            # This is a ticket
                            tickets[key] = value

                    self.state = {
                        'total': len(tickets),
                        'completed': 0,
                        'failed': 0,
                        'processing': 0,
                        'unknown': 0,
                        'tickets': tickets
                    }
                    logger.info(f"Migrated {len(tickets)} tickets from old format to new format")
                    self._save_state()
                else:
                    # Clean new format
                    self.state = loaded_state

                ticket_count = len(self.state.get('tickets', {}))
                logger.info(f"Loaded state for {ticket_count} tickets from {self.state_file}")

            except json.JSONDecodeError as e:
                logger.error(f"Failed to load state file: {e}")
                self.state = self._get_empty_state()
            except Exception as e:
                logger.error(f"Unexpected error loading state: {e}")
                self.state = self._get_empty_state()
        else:
            logger.info("No existing state file found, starting fresh")
            self.state = self._get_empty_state()

    def _get_empty_state(self) -> Dict:
        """Get empty state structure"""
        return {
            'total': 0,
            'completed': 0,
            'failed': 0,
            'processing': 0,
            'unknown': 0,
            'tickets': {}
        }

    def _save_state(self) -> None:
        """Save state to JSON file"""
        try:
            # Ensure tickets sub-dictionary exists
            if 'tickets' not in self.state:
                # Migrate old format
                tickets = {}
                stats = {'total': 0, 'completed': 0, 'failed': 0, 'processing': 0, 'unknown': 0}

                for key, value in self.state.items():
                    if key in stats:
                        stats[key] = value
                    else:
                        tickets[key] = value

                self.state = {
                    'total': stats.get('total', len(tickets)),
                    'completed': stats.get('completed', 0),
                    'failed': stats.get('failed', 0),
                    'processing': stats.get('processing', 0),
                    'unknown': stats.get('unknown', 0),
                    'tickets': tickets
                }

            with open(self.state_file, 'w', encoding='utf-8') as f:
                json.dump(self.state, f, indent=2, default=str)
            logger.debug(f"Saved state to {self.state_file}")
        except Exception as e:
            logger.error(f"Failed to save state: {e}")

    def _cleanup_old_entries(self) -> None:
        """Remove entries older than retention period"""
        cutoff_time = time.time() - (self.retention_days * 24 * 60 * 60)
        cleaned_count = 0

        # Only iterate over tickets sub-dictionary
        tickets = self.state.get('tickets', {})
        keys_to_remove = []
        for key, data in tickets.items():
            # Handle both dict and int formats for backwards compatibility
            if isinstance(data, dict):
                processed_at = data.get('processed_at', 0)
            elif isinstance(data, (int, float)):
                processed_at = data
            else:
                continue

            if processed_at < cutoff_time:
                keys_to_remove.append(key)
                cleaned_count += 1

        for key in keys_to_remove:
            del self.state['tickets'][key]

        if cleaned_count > 0:
            logger.info(f"Cleaned up {cleaned_count} old state entries")
            self._save_state()

    def is_processed(self, issue_key: str) -> bool:
        """
        Check if an issue has already been processed

        Args:
            issue_key: JIRA issue key (e.g., "KAN-1")

        Returns:
            True if issue was already processed, False otherwise
        """
        tickets = self.state.get('tickets', {})
        if issue_key in tickets:
            entry = tickets[issue_key]
            status = entry.get('status', 'unknown')
            logger.debug(f"Issue {issue_key} already processed (status: {status})")
            return True
        return False

    def mark_processed(
        self,
        issue_key: str,
        status: str = "completed",
        metadata: Optional[Dict] = None
    ) -> None:
        """
        Mark an issue as processed

        Args:
            issue_key: JIRA issue key
            status: Processing status (processing, completed, failed)
            metadata: Optional additional data to store
        """
        timestamp = time.time()
        iso_timestamp = datetime.fromtimestamp(timestamp).isoformat()

        # Ensure tickets sub-dictionary exists
        if 'tickets' not in self.state:
            self.state['tickets'] = {}

        self.state['tickets'][issue_key] = {
            'status': status,
            'processed_at': timestamp,
            'iso_timestamp': iso_timestamp,
            'metadata': metadata or {}
        }

        # Update total count
        self.state['total'] = len(self.state.get('tickets', {}))

        self._save_state()
        logger.info(f"Marked issue {issue_key} as {status}")

    def mark_processing(self, issue_key: str) -> None:
        """Mark an issue as currently being processed"""
        self.mark_processed(issue_key, status="processing")

    def mark_completed(self, issue_key: str, metadata: Optional[Dict] = None) -> None:
        """Mark an issue as successfully processed"""
        self.mark_processed(issue_key, status="completed", metadata=metadata)

    def mark_failed(self, issue_key: str, error: str) -> None:
        """Mark an issue processing as failed"""
        self.mark_processed(
            issue_key,
            status="failed",
            metadata={'error': error}
        )

    def get_status(self, issue_key: str) -> Optional[str]:
        """
        Get processing status of an issue

        Args:
            issue_key: JIRA issue key

        Returns:
            Status string or None if not found
        """
        tickets = self.state.get('tickets', {})
        if issue_key in tickets:
            return tickets[issue_key].get('status')
        return None

    def get_metadata(self, issue_key: str) -> Dict:
        """
        Get metadata for a processed issue

        Args:
            issue_key: JIRA issue key

        Returns:
            Metadata dict or empty dict if not found
        """
        tickets = self.state.get('tickets', {})
        if issue_key in tickets:
            return tickets[issue_key].get('metadata', {})
        return {}

    def list_processed(self, status_filter: Optional[str] = None) -> List[str]:
        """
        List all processed issue keys

        Args:
            status_filter: Optional filter by status

        Returns:
            List of issue keys
        """
        tickets = self.state.get('tickets', {})

        if status_filter:
            return [
                key for key, data in tickets.items()
                if isinstance(data, dict) and data.get('status') == status_filter
            ]
        return list(tickets.keys())

    def get_stats(self) -> Dict:
        """
        Get statistics about processed tickets

        Returns:
            Dictionary with processing statistics
        """
        # Get tickets sub-dictionary
        tickets = self.state.get('tickets', {})

        stats = {
            'total': len(tickets),
            'completed': 0,
            'failed': 0,
            'processing': 0,
            'unknown': 0
        }

        for data in tickets.values():
            # Handle both dict and int formats
            if isinstance(data, dict):
                status = data.get('status', 'unknown')
            elif isinstance(data, int):
                # Old format: timestamp only, assume unknown
                status = 'unknown'
            else:
                status = 'unknown'

            if status in stats:
                stats[status] += 1
            else:
                stats['unknown'] += 1

        return stats


# Global state tracker instance (lazy loaded)
_state_tracker: Optional[StateTracker] = None


def get_state_tracker() -> StateTracker:
    """
    Get or create global state tracker instance
    """
    global _state_tracker
    if _state_tracker is None:
        _state_tracker = StateTracker()
    return _state_tracker
