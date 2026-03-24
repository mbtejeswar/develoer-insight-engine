#!/usr/bin/env python3
"""
FinGuard AI Dataset Generator
=============================
Generates a comprehensive, realistic JIRA dataset for a Financial AI Platform.

Project: FinGuard AI - Intelligent Fraud Detection & Risk Management Platform
Domain: B2B Financial Services (Fraud Detection, AML, Credit Risk, Regulatory Compliance)

Workflow (12-stage enterprise SDLC):
    Open → Requirement Analysis → Requirement Review → Ready for Development →
    In Development → In Code Review → Ready for Testing → In Testing →
    Ready for UAT → In UAT → Pre-Production → Production Complete

Outputs:
    - finguard_tickets.csv (15,000+ tickets)
    - finguard_transitions.csv (status change history)
    - finguard_comments.csv (ticket comments/discussions)
    - finguard_users.csv (15 team members)
    - finguard_sprints.csv (26 sprints of activity)
    - finguard_jira_import.csv (ready for Jira bulk import)

Author: Developer Insight Engine Research Team
"""

import csv
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path
import hashlib
import json

# ============================================================================
# CONFIGURATION
# ============================================================================

OUTPUT_DIR = Path(__file__).parent.parent / "dataset"
OUTPUT_DIR.mkdir(exist_ok=True)

RANDOM_SEED = 42
random.seed(RANDOM_SEED)

PROJECT_KEY = "FG"  # FinGuard
PROJECT_NAME = "FinGuard AI - Intelligent Fraud Detection & Risk Management Platform"
PROJECT_START_DATE = datetime(2024, 1, 8)  # First Monday of 2024
SPRINT_DURATION_DAYS = 14
NUM_SPRINTS = 26  # 1 year of development

# Target ticket counts
TARGET_EPICS = 12
TARGET_STORIES = 1500
TARGET_TASKS = 8000
TARGET_SUBTASKS = 5000
TARGET_BUGS = 1500
# Total: ~16,000 tickets

# ============================================================================
# WORKFLOW DEFINITION - 12 Stage Enterprise SDLC
# ============================================================================

STATUSES = [
    "Open",
    "Requirement Analysis",
    "Requirement Review",
    "Ready for Development",
    "In Development",
    "In Code Review",
    "Ready for Testing",
    "In Testing",
    "Ready for UAT",
    "In UAT",
    "Pre-Production",
    "Production Complete",
]

# Additional statuses for edge cases
STATUSES_EXTENDED = STATUSES + ["Blocked", "On Hold", "Cancelled"]

# Workflow transitions (what status can move to what)
STATUS_TRANSITIONS = {
    "Open": ["Requirement Analysis", "Cancelled"],
    "Requirement Analysis": ["Requirement Review", "Open", "On Hold"],
    "Requirement Review": ["Ready for Development", "Requirement Analysis", "On Hold"],
    "Ready for Development": ["In Development", "Requirement Analysis"],
    "In Development": ["In Code Review", "Blocked", "Ready for Development"],
    "In Code Review": ["Ready for Testing", "In Development", "Blocked"],
    "Ready for Testing": ["In Testing", "In Development"],
    "In Testing": ["Ready for UAT", "In Development", "Blocked"],
    "Ready for UAT": ["In UAT", "In Testing"],
    "In UAT": ["Pre-Production", "In Testing", "Blocked"],
    "Pre-Production": ["Production Complete", "In UAT", "Blocked"],
    "Production Complete": [],
    "Blocked": ["In Development", "In Code Review", "In Testing", "In UAT", "Pre-Production"],
    "On Hold": ["Requirement Analysis", "Requirement Review", "Cancelled"],
    "Cancelled": [],
}

# Weights for tickets that are NOT completed
STATUS_WEIGHTS_OPEN = {
    "Open": 0.05,
    "Requirement Analysis": 0.10,
    "Requirement Review": 0.08,
    "Ready for Development": 0.10,
    "In Development": 0.25,
    "In Code Review": 0.12,
    "Ready for Testing": 0.05,
    "In Testing": 0.10,
    "Ready for UAT": 0.03,
    "In UAT": 0.05,
    "Pre-Production": 0.02,
    "Blocked": 0.05,
}

# Role responsible for each status transition
STATUS_ROLE_RESPONSIBILITY = {
    "Open": ["Product Manager", "Engineering Manager"],
    "Requirement Analysis": ["Product Manager", "Tech Lead"],
    "Requirement Review": ["Tech Lead", "Engineering Manager"],
    "Ready for Development": ["Tech Lead"],
    "In Development": ["Engineer"],
    "In Code Review": ["Engineer", "Tech Lead"],
    "Ready for Testing": ["QA Lead"],
    "In Testing": ["QA"],
    "Ready for UAT": ["QA Lead", "Product Manager"],
    "In UAT": ["Product Manager", "QA"],
    "Pre-Production": ["DevOps", "SRE"],
    "Production Complete": ["DevOps", "Engineering Manager"],
    "Blocked": ["Engineer", "Tech Lead"],
    "On Hold": ["Product Manager", "Engineering Manager"],
}

PRIORITIES = ["Highest", "High", "Medium", "Low", "Lowest"]
PRIORITY_WEIGHTS = [0.1, 0.25, 0.35, 0.2, 0.1]

# ============================================================================
# TEAM DEFINITION - 15 USERS WITH REALISTIC ROLES
# ============================================================================

USERS = [
    # Leadership
    {"id": "U001", "name": "Rajesh Kumar", "email": "rajesh.kumar@finguard.ai", "role": "Engineering Manager", "department": "Engineering", "seniority": "Senior", "role_type": "Engineering Manager"},
    {"id": "U002", "name": "Sarah Chen", "email": "sarah.chen@finguard.ai", "role": "Product Manager", "department": "Product", "seniority": "Senior", "role_type": "Product Manager"},
    {"id": "U003", "name": "Michael Torres", "email": "michael.torres@finguard.ai", "role": "Tech Lead - ML", "department": "Engineering", "seniority": "Senior", "role_type": "Tech Lead"},

    # ML/Data Science Team
    {"id": "U004", "name": "Priya Sharma", "email": "priya.sharma@finguard.ai", "role": "Senior ML Engineer", "department": "Engineering", "seniority": "Senior", "role_type": "Engineer"},
    {"id": "U005", "name": "David Kim", "email": "david.kim@finguard.ai", "role": "ML Engineer", "department": "Engineering", "seniority": "Mid", "role_type": "Engineer"},
    {"id": "U006", "name": "Aisha Patel", "email": "aisha.patel@finguard.ai", "role": "Data Scientist", "department": "Data Science", "seniority": "Mid", "role_type": "Engineer"},
    {"id": "U007", "name": "James Wilson", "email": "james.wilson@finguard.ai", "role": "Data Engineer", "department": "Engineering", "seniority": "Mid", "role_type": "Engineer"},

    # Backend/Platform Team
    {"id": "U008", "name": "Elena Rodriguez", "email": "elena.rodriguez@finguard.ai", "role": "Senior Backend Engineer", "department": "Engineering", "seniority": "Senior", "role_type": "Engineer"},
    {"id": "U009", "name": "Kevin Zhang", "email": "kevin.zhang@finguard.ai", "role": "Backend Engineer", "department": "Engineering", "seniority": "Mid", "role_type": "Engineer"},
    {"id": "U010", "name": "Fatima Al-Hassan", "email": "fatima.alhassan@finguard.ai", "role": "Platform Engineer", "department": "Engineering", "seniority": "Mid", "role_type": "Engineer"},

    # DevOps/SRE
    {"id": "U011", "name": "Chris Johnson", "email": "chris.johnson@finguard.ai", "role": "Senior DevOps Engineer", "department": "SRE", "seniority": "Senior", "role_type": "DevOps"},
    {"id": "U012", "name": "Ananya Rao", "email": "ananya.rao@finguard.ai", "role": "SRE Engineer", "department": "SRE", "seniority": "Mid", "role_type": "SRE"},

    # QA/Compliance
    {"id": "U013", "name": "Robert Martinez", "email": "robert.martinez@finguard.ai", "role": "QA Lead", "department": "Quality", "seniority": "Senior", "role_type": "QA Lead"},
    {"id": "U014", "name": "Jennifer Lee", "email": "jennifer.lee@finguard.ai", "role": "Compliance Engineer", "department": "Compliance", "seniority": "Senior", "role_type": "QA"},
    {"id": "U015", "name": "Omar Hassan", "email": "omar.hassan@finguard.ai", "role": "Security Engineer", "department": "Security", "seniority": "Mid", "role_type": "Engineer"},
]

# ============================================================================
# EPIC DEFINITIONS - 12 PRODUCT AREAS
# ============================================================================

EPICS = [
    {
        "key": f"{PROJECT_KEY}-1",
        "name": "Platform Infrastructure & Core Services",
        "description": """Core platform infrastructure including API gateway, service mesh, message queues, and foundational microservices architecture for the FinGuard platform.

**Scope:**
- Kubernetes cluster setup and management
- Service mesh implementation (Istio)
- Message queue infrastructure (Kafka)
- Database clusters (PostgreSQL, Redis)
- Monitoring and observability stack

**Success Criteria:**
- 99.99% platform availability
- <50ms P99 latency for internal service calls
- Auto-scaling capable of 10x traffic spikes""",
        "component": "Infrastructure",
        "owner": "U011",
        "priority": "Highest",
    },
    {
        "key": f"{PROJECT_KEY}-2",
        "name": "Real-Time Fraud Detection Engine",
        "description": """ML-powered real-time transaction fraud detection system using ensemble models, behavioral analytics, and graph-based anomaly detection.

**Scope:**
- Real-time scoring pipeline (<100ms latency)
- Ensemble ML models (XGBoost, Neural Networks)
- Graph-based fraud ring detection
- Behavioral biometrics analysis
- Device fingerprinting and IP risk scoring

**Success Criteria:**
- AUC-ROC > 0.95
- Precision > 99.5% at 80% recall
- P99 latency < 100ms
- False positive rate < 0.5%""",
        "component": "Fraud Detection",
        "owner": "U003",
        "priority": "Highest",
    },
    {
        "key": f"{PROJECT_KEY}-3",
        "name": "Credit Risk Scoring Models",
        "description": """Credit risk assessment models including traditional scorecards, ML-based risk models, and explainable AI components for loan underwriting decisions.

**Scope:**
- Traditional logistic regression scorecards
- Gradient boosting credit models
- SHAP-based explainability
- Income verification models
- Portfolio risk aggregation

**Success Criteria:**
- Gini coefficient > 0.45
- Model meets fair lending requirements
- Full adverse action reason code support
- IFRS 9 compliant ECL calculations""",
        "component": "Credit Risk",
        "owner": "U004",
        "priority": "High",
    },
    {
        "key": f"{PROJECT_KEY}-4",
        "name": "Anti-Money Laundering (AML) System",
        "description": """Comprehensive AML solution including transaction monitoring, suspicious activity detection, customer risk profiling, and regulatory reporting.

**Scope:**
- Transaction monitoring rule engine
- Network analysis for money laundering patterns
- Customer risk rating models
- SAR/CTR automated filing
- Sanctions and PEP screening

**Success Criteria:**
- 95% detection rate for known typologies
- SAR filing SLA compliance
- Zero missed CTR filings
- <2% false positive rate for sanctions""",
        "component": "AML",
        "owner": "U006",
        "priority": "Highest",
    },
    {
        "key": f"{PROJECT_KEY}-5",
        "name": "KYC & Customer Onboarding",
        "description": """Automated KYC verification system including document OCR, identity verification, sanctions screening, and risk-based customer due diligence.

**Scope:**
- Document OCR and data extraction
- Biometric liveness detection
- Identity matching and deduplication
- Beneficial ownership verification
- Risk-based CDD/EDD workflows

**Success Criteria:**
- 99% document OCR accuracy
- <5 minute onboarding time
- 100% sanctions screening coverage
- Automated CDD for 80% of customers""",
        "component": "KYC",
        "owner": "U008",
        "priority": "High",
    },
    {
        "key": f"{PROJECT_KEY}-6",
        "name": "Data Pipeline & Feature Store",
        "description": """Real-time and batch data pipelines, feature engineering platform, and ML feature store for consistent feature serving across training and inference.

**Scope:**
- Kafka-based real-time ingestion
- Feature store implementation (Feast)
- Data quality monitoring
- CDC pipelines for databases
- Data catalog and lineage tracking

**Success Criteria:**
- 1M events/minute throughput
- <5 minute feature freshness for real-time
- 100% data lineage coverage
- <0.1% data quality issues""",
        "component": "Data Platform",
        "owner": "U007",
        "priority": "High",
    },
    {
        "key": f"{PROJECT_KEY}-7",
        "name": "Regulatory Compliance & Reporting",
        "description": """Automated regulatory reporting for SEC, FINRA, Basel III/IV, GDPR, CCPA. Includes audit trails, data lineage, and compliance dashboards.

**Scope:**
- Automated regulatory report generation
- Comprehensive audit trails
- Model risk management documentation
- GDPR/CCPA DSR handling
- Fair lending analysis and monitoring

**Success Criteria:**
- Zero regulatory report misses
- Complete audit trail for all decisions
- 30-day DSR completion SLA
- SR 11-7 compliant model documentation""",
        "component": "Compliance",
        "owner": "U014",
        "priority": "Highest",
    },
    {
        "key": f"{PROJECT_KEY}-8",
        "name": "Model Monitoring & MLOps",
        "description": """Production ML monitoring including model drift detection, performance tracking, A/B testing framework, and automated retraining pipelines.

**Scope:**
- Model registry with versioning
- Drift detection (data and concept)
- A/B testing framework
- Automated retraining pipelines
- Model fairness monitoring

**Success Criteria:**
- Drift detection within 24 hours
- Model performance within 5% of baseline
- Zero unmonitored production models
- Quarterly model validation compliance""",
        "component": "MLOps",
        "owner": "U005",
        "priority": "High",
    },
    {
        "key": f"{PROJECT_KEY}-9",
        "name": "API & Integration Layer",
        "description": """External API gateway, partner integrations, webhook management, and SDK development for client applications.

**Scope:**
- REST API for all services
- Banking core integrations (FIS, Fiserv)
- Payment network integrations (Visa, MC)
- Credit bureau integrations
- Client SDKs (Python, Java, Node.js)

**Success Criteria:**
- 99.9% API availability
- <200ms P99 API latency
- Complete API documentation
- 100% partner SLA compliance""",
        "component": "Integrations",
        "owner": "U009",
        "priority": "Medium",
    },
    {
        "key": f"{PROJECT_KEY}-10",
        "name": "Security & Access Control",
        "description": """Platform security including encryption, access control, secrets management, SOC2 compliance, and security monitoring.

**Scope:**
- Encryption at rest and in transit
- RBAC/ABAC implementation
- Secrets management (Vault)
- Security event monitoring
- Penetration testing

**Success Criteria:**
- SOC2 Type II certification
- Zero critical security findings
- 100% encryption coverage
- <4 hour security incident response""",
        "component": "Security",
        "owner": "U015",
        "priority": "Highest",
    },
    {
        "key": f"{PROJECT_KEY}-11",
        "name": "Analytics & Dashboards",
        "description": """Business intelligence dashboards, fraud analytics, portfolio risk views, and executive reporting capabilities.

**Scope:**
- Real-time fraud analytics dashboard
- Portfolio risk monitoring
- Self-service analytics (Looker)
- Regulatory reporting dashboard
- Operational metrics and SLA monitoring

**Success Criteria:**
- Real-time dashboard refresh (<30s)
- Executive reports within 1 hour of market close
- Self-service adoption by 80% of analysts
- Complete operational visibility""",
        "component": "Analytics",
        "owner": "U002",
        "priority": "Medium",
    },
    {
        "key": f"{PROJECT_KEY}-12",
        "name": "Testing & Quality Assurance",
        "description": """Comprehensive testing framework including unit tests, integration tests, load testing, chaos engineering, and regulatory validation.

**Scope:**
- E2E integration test suite
- Load testing framework (k6)
- Chaos engineering tests
- Regulatory validation tests
- API contract testing

**Success Criteria:**
- 80% code coverage
- All critical paths tested E2E
- Monthly chaos engineering drills
- 100% regulatory test coverage""",
        "component": "Quality",
        "owner": "U013",
        "priority": "High",
    },
]

# ============================================================================
# STORY/TASK TEMPLATES BY EPIC
# ============================================================================

STORY_TEMPLATES = {
    "Infrastructure": [
        ("Implement Kubernetes cluster autoscaling for {env} environment",
         """**User Story:**
As a Platform Engineer, I need to set up horizontal pod autoscaler (HPA) and cluster autoscaler for dynamic resource management based on transaction volume.

**Acceptance Criteria:**
- [ ] HPA configured for all critical services
- [ ] Cluster autoscaler deployed and tested
- [ ] Can handle 10x traffic spikes during market hours
- [ ] Auto-scale down during off-peak hours
- [ ] Alerting configured for scaling events

**Technical Notes:**
- Use metrics-server for HPA metrics
- Configure PodDisruptionBudgets for graceful scaling
- Set appropriate min/max replica counts"""),

        ("Configure service mesh with Istio for microservices",
         """**User Story:**
As a Platform Engineer, I need to deploy Istio service mesh with mTLS, traffic management, and observability for secure inter-service communication.

**Acceptance Criteria:**
- [ ] Istio control plane deployed
- [ ] mTLS enabled for all service-to-service communication
- [ ] Circuit breaker patterns configured
- [ ] Distributed tracing enabled
- [ ] Traffic routing policies defined

**Technical Notes:**
- Use Istio 1.20+ for latest security features
- Configure retry policies with exponential backoff
- Enable access logging for audit compliance"""),

        ("Set up PostgreSQL high-availability cluster",
         """**User Story:**
As a Data Engineer, I need a highly available PostgreSQL cluster with automatic failover to ensure data durability and availability.

**Acceptance Criteria:**
- [ ] Patroni-based HA cluster deployed
- [ ] Automatic failover tested and documented
- [ ] RPO < 1 minute achieved
- [ ] RTO < 5 minutes achieved
- [ ] Backup and restore procedures documented

**Technical Notes:**
- Use synchronous replication for critical tables
- Configure connection pooling with PgBouncer
- Set up WAL archiving to S3"""),

        ("Implement Redis cluster for session and cache management",
         """**User Story:**
As a Backend Engineer, I need a Redis Sentinel cluster for distributed caching and session storage supporting high-volume concurrent sessions.

**Acceptance Criteria:**
- [ ] Redis Sentinel cluster with 3 nodes deployed
- [ ] Support for 100K concurrent sessions validated
- [ ] Automatic failover tested
- [ ] Cache eviction policies configured
- [ ] Monitoring dashboards created

**Technical Notes:**
- Use Redis 7.x for latest features
- Configure maxmemory-policy as allkeys-lru
- Enable persistence with RDB + AOF"""),

        ("Configure Kafka cluster for event streaming",
         """**User Story:**
As a Data Engineer, I need an Apache Kafka cluster for transaction event streaming with proper topic partitioning and high throughput.

**Acceptance Criteria:**
- [ ] Kafka cluster with 5 brokers deployed
- [ ] Topic partitioning strategy defined
- [ ] 500K events/second throughput achieved
- [ ] Consumer lag monitoring configured
- [ ] Data retention policies set

**Technical Notes:**
- Use KRaft mode (no ZooKeeper)
- Configure min.insync.replicas=2
- Enable compression (lz4)"""),

        ("Implement API rate limiting and throttling",
         """**User Story:**
As a Backend Engineer, I need a rate limiting service using token bucket algorithm with different tiers for partner vs internal APIs.

**Acceptance Criteria:**
- [ ] Rate limiting service deployed
- [ ] Token bucket algorithm implemented
- [ ] Different rate limits per API tier
- [ ] Rate limit headers in responses
- [ ] Admin UI for configuration

**Technical Notes:**
- Use Redis for distributed rate limiting
- Implement sliding window algorithm
- Return 429 with Retry-After header"""),

        ("Set up Elasticsearch cluster for log aggregation",
         """**User Story:**
As an SRE, I need an ELK stack deployment for centralized logging with 30-day retention and real-time search capability.

**Acceptance Criteria:**
- [ ] Elasticsearch cluster with 3 data nodes
- [ ] Logstash pipelines configured
- [ ] Kibana dashboards created
- [ ] 30-day retention with ILM policies
- [ ] Alerting rules configured

**Technical Notes:**
- Use Elasticsearch 8.x with security enabled
- Configure shard allocation based on node capacity
- Implement structured logging format"""),

        ("Configure Terraform IaC for {cloud} infrastructure",
         """**User Story:**
As a DevOps Engineer, I need Infrastructure as Code setup for reproducible deployments including staging and production environments.

**Acceptance Criteria:**
- [ ] Terraform modules for all infrastructure
- [ ] State management with remote backend
- [ ] Staging and production workspaces
- [ ] CI/CD integration for plan/apply
- [ ] Documentation and runbooks created

**Technical Notes:**
- Use Terraform 1.6+ with native testing
- Implement module versioning
- Configure drift detection"""),

        ("Implement blue-green deployment pipeline",
         """**User Story:**
As a DevOps Engineer, I need a zero-downtime deployment strategy with automated rollback capability integrated with CI/CD.

**Acceptance Criteria:**
- [ ] Blue-green deployment configured
- [ ] Automated health checks before cutover
- [ ] One-click rollback capability
- [ ] Deployment metrics tracking
- [ ] Runbook for manual intervention

**Technical Notes:**
- Use Kubernetes native deployment strategies
- Configure readiness probes properly
- Implement gradual traffic shifting"""),

        ("Set up Prometheus and Grafana monitoring stack",
         """**User Story:**
As an SRE, I need comprehensive monitoring with custom metrics, alerting rules, and SLO dashboards for all services.

**Acceptance Criteria:**
- [ ] Prometheus deployed with proper scrape configs
- [ ] Grafana dashboards for all services
- [ ] SLO dashboards with burn rate alerts
- [ ] PagerDuty/OpsGenie integration
- [ ] Runbooks linked to alerts

**Technical Notes:**
- Use Prometheus Operator for k8s native deployment
- Implement recording rules for common queries
- Configure alert manager for routing"""),

        ("Configure disaster recovery for {region} region",
         """**User Story:**
As an SRE, I need cross-region DR setup with automated failover meeting annual DR drill compliance requirements.

**Acceptance Criteria:**
- [ ] DR region infrastructure provisioned
- [ ] Data replication configured
- [ ] Automated failover tested
- [ ] DR drill procedures documented
- [ ] RTO/RPO SLAs validated

**Technical Notes:**
- Use active-passive configuration
- Configure DNS failover with health checks
- Implement runbooks for manual DR activation"""),

        ("Implement secrets management with HashiCorp Vault",
         """**User Story:**
As a Security Engineer, I need centralized secrets management with dynamic credentials and audit logging for all services.

**Acceptance Criteria:**
- [ ] Vault cluster deployed in HA mode
- [ ] Dynamic database credentials configured
- [ ] Kubernetes auth method enabled
- [ ] Audit logging to SIEM
- [ ] Secret rotation policies defined

**Technical Notes:**
- Use Vault 1.15+ with integrated storage
- Configure auto-unseal with cloud KMS
- Implement emergency break-glass procedures"""),
    ],

    "Fraud Detection": [
        ("Build real-time transaction scoring pipeline",
         """**User Story:**
As a Data Scientist, I need a streaming ML inference pipeline using Flink that processes transactions and returns fraud scores in <100ms P99 latency.

**Acceptance Criteria:**
- [ ] Flink job deployed on Kubernetes
- [ ] Model serving integrated with low latency
- [ ] Feature computation in real-time
- [ ] P99 latency < 100ms validated
- [ ] Monitoring and alerting configured

**Technical Notes:**
- Use Flink 1.18 with Table API
- Implement async I/O for external lookups
- Configure checkpointing for fault tolerance"""),

        ("Train gradient boosting fraud detection model v{version}",
         """**User Story:**
As a Data Scientist, I need an XGBoost model trained on 12 months of labeled transaction data with high precision for fraud detection.

**Acceptance Criteria:**
- [ ] Model trained on historical data
- [ ] AUC-ROC > 0.95 achieved
- [ ] Precision > 99.5% at target recall
- [ ] Feature importance documented
- [ ] Model card completed

**Technical Notes:**
- Use XGBoost with GPU acceleration
- Implement SMOTE for class imbalance
- Cross-validate with time-based splits"""),

        ("Implement graph-based fraud ring detection",
         """**User Story:**
As a Data Scientist, I need a graph neural network for detecting coordinated fraud patterns and identifying suspicious account clusters.

**Acceptance Criteria:**
- [ ] Graph database deployed (Neo4j)
- [ ] GNN model trained and deployed
- [ ] Fraud ring detection algorithms implemented
- [ ] Investigation UI for analysts
- [ ] Performance metrics tracked

**Technical Notes:**
- Use GraphSAGE for inductive learning
- Implement community detection algorithms
- Configure real-time graph updates"""),

        ("Build behavioral biometrics feature extraction",
         """**User Story:**
As an ML Engineer, I need to extract typing patterns, mouse movements, and session behavior features for device fingerprinting.

**Acceptance Criteria:**
- [ ] JavaScript SDK for behavioral capture
- [ ] Feature extraction pipeline built
- [ ] Privacy-preserving aggregation implemented
- [ ] Feature store integration completed
- [ ] Documentation and examples provided

**Technical Notes:**
- Capture keystroke dynamics and mouse movements
- Use differential privacy for aggregation
- Store features in real-time feature store"""),

        ("Create velocity rules engine for transaction limits",
         """**User Story:**
As a Backend Engineer, I need a configurable rules engine for velocity checks including transaction count, amount limits, and geographic patterns.

**Acceptance Criteria:**
- [ ] Rules engine framework deployed
- [ ] Admin UI for rule configuration
- [ ] Real-time evaluation implemented
- [ ] Rule versioning and audit trail
- [ ] Performance benchmarks documented

**Technical Notes:**
- Use Drools or similar rules engine
- Implement rule caching for performance
- Configure A/B testing for rule changes"""),

        ("Implement merchant category risk scoring",
         """**User Story:**
As a Data Scientist, I need MCC-based risk scoring with dynamic risk adjustment based on historical fraud rates per category.

**Acceptance Criteria:**
- [ ] MCC risk scores calculated
- [ ] Dynamic adjustment algorithm implemented
- [ ] Daily score refresh automated
- [ ] Integration with scoring pipeline
- [ ] Validation against known fraud

**Technical Notes:**
- Use Bayesian updating for score adjustment
- Implement smoothing for low-volume MCCs
- Configure override capability for analysts"""),

        ("Build IP geolocation and device fingerprinting service",
         """**User Story:**
As a Backend Engineer, I need real-time IP risk scoring and device fingerprint matching with integration to external intelligence APIs.

**Acceptance Criteria:**
- [ ] IP geolocation service deployed
- [ ] Device fingerprinting implemented
- [ ] MaxMind integration completed
- [ ] Caching layer for performance
- [ ] Risk score API documented

**Technical Notes:**
- Use MaxMind GeoIP2 for geolocation
- Implement FingerprintJS for device ID
- Cache IP lookups with 1-hour TTL"""),

        ("Train neural network model for card-not-present fraud",
         """**User Story:**
As a Data Scientist, I need a deep learning model for e-commerce transaction fraud handling the high class imbalance (0.1% fraud rate).

**Acceptance Criteria:**
- [ ] Neural network architecture designed
- [ ] Class imbalance handled properly
- [ ] Model trained and validated
- [ ] Inference latency < 50ms
- [ ] Model documentation completed

**Technical Notes:**
- Use focal loss for class imbalance
- Implement attention mechanism for sequences
- Deploy on GPU for inference"""),

        ("Implement synthetic identity detection algorithm",
         """**User Story:**
As a Data Scientist, I need to detect synthetic identities using pattern analysis across SSN, name, and address combinations.

**Acceptance Criteria:**
- [ ] Detection algorithm implemented
- [ ] Pattern matching across data elements
- [ ] Integration with onboarding flow
- [ ] False positive rate < 1%
- [ ] Investigation workflow defined

**Technical Notes:**
- Use fuzzy matching for name variations
- Implement SSN validation rules
- Cross-reference with credit bureau data"""),

        ("Build account takeover detection system",
         """**User Story:**
As a Security Engineer, I need to monitor for credential stuffing, session hijacking, and unusual account access patterns.

**Acceptance Criteria:**
- [ ] Login anomaly detection deployed
- [ ] Session behavior monitoring implemented
- [ ] Real-time alerting configured
- [ ] User notification system integrated
- [ ] Investigation dashboard created

**Technical Notes:**
- Track login velocity and geography
- Implement device binding verification
- Use ML for behavioral anomaly detection"""),

        ("Create fraud case management workflow",
         """**User Story:**
As a Product Manager, I need an investigator workflow for fraud case review, decision documentation, and feedback loop to models.

**Acceptance Criteria:**
- [ ] Case management UI implemented
- [ ] Workflow states defined
- [ ] Decision documentation captured
- [ ] Feedback loop to ML models
- [ ] SLA tracking and reporting

**Technical Notes:**
- Implement role-based case assignment
- Create audit trail for all actions
- Integrate with SAR filing workflow"""),

        ("Implement real-time fraud alerting system",
         """**User Story:**
As a Backend Engineer, I need push notifications and webhooks for fraud alerts with configurable alert thresholds per client.

**Acceptance Criteria:**
- [ ] Alert generation service deployed
- [ ] Webhook delivery system implemented
- [ ] Alert configuration per client
- [ ] Delivery retry logic configured
- [ ] Alert analytics dashboard created

**Technical Notes:**
- Use message queue for alert delivery
- Implement exponential backoff for retries
- Support multiple notification channels"""),
    ],

    "Credit Risk": [
        ("Build traditional credit scorecard model",
         """**User Story:**
As a Data Scientist, I need a logistic regression scorecard using bureau data that is compliant with fair lending requirements.

**Acceptance Criteria:**
- [ ] Scorecard model developed
- [ ] Fair lending compliance validated
- [ ] Adverse action reason codes generated
- [ ] Model documentation completed
- [ ] Regulatory approval obtained

**Technical Notes:**
- Use WoE binning for continuous variables
- Implement ECOA compliance checks
- Generate score to PD mapping"""),

        ("Implement ML-based credit risk model",
         """**User Story:**
As a Data Scientist, I need a gradient boosting model for credit decisioning with a complete model card including fairness metrics.

**Acceptance Criteria:**
- [ ] GBM model trained and validated
- [ ] Fairness metrics calculated and documented
- [ ] Model card completed per SR 11-7
- [ ] A/B testing framework integrated
- [ ] Performance monitoring configured

**Technical Notes:**
- Use LightGBM for training efficiency
- Implement disparate impact testing
- Configure champion/challenger framework"""),

        ("Create SHAP-based model explainability module",
         """**User Story:**
As an ML Engineer, I need to generate feature importance explanations for individual credit decisions with adverse action reason codes.

**Acceptance Criteria:**
- [ ] SHAP integration implemented
- [ ] Reason code generation automated
- [ ] API for explanations deployed
- [ ] Performance within latency SLA
- [ ] Documentation and examples provided

**Technical Notes:**
- Use TreeSHAP for tree-based models
- Pre-compute background data for speed
- Map SHAP values to reason codes"""),

        ("Build income verification prediction model",
         """**User Story:**
As a Data Scientist, I need to predict stated income accuracy using alternative data sources to reduce manual verification by 40%.

**Acceptance Criteria:**
- [ ] Prediction model developed
- [ ] Alternative data sources integrated
- [ ] 40% reduction in manual verification achieved
- [ ] False negative rate acceptable
- [ ] Audit trail for decisions

**Technical Notes:**
- Use bank transaction data for income estimation
- Implement confidence thresholds
- Create manual review queue for edge cases"""),

        ("Implement portfolio risk aggregation engine",
         """**User Story:**
As a Risk Analyst, I need to aggregate individual loan risks into portfolio-level metrics supporting stress testing scenarios.

**Acceptance Criteria:**
- [ ] Aggregation engine implemented
- [ ] Stress testing framework integrated
- [ ] Concentration risk metrics calculated
- [ ] Regulatory reports generated
- [ ] Dashboard visualization created

**Technical Notes:**
- Implement Monte Carlo simulation
- Support multiple stress scenarios
- Calculate VaR and CVaR metrics"""),

        ("Create expected credit loss (ECL) calculator",
         """**User Story:**
As a Risk Analyst, I need an IFRS 9 compliant ECL calculation for loan provisioning supporting PD, LGD, and EAD modeling.

**Acceptance Criteria:**
- [ ] ECL calculation implemented
- [ ] IFRS 9 staging logic configured
- [ ] PD/LGD/EAD models integrated
- [ ] Regulatory reporting generated
- [ ] Audit documentation completed

**Technical Notes:**
- Implement 12-month and lifetime ECL
- Support point-in-time and through-the-cycle PD
- Configure macroeconomic scenarios"""),

        ("Build credit limit optimization model",
         """**User Story:**
As a Data Scientist, I need ML-based credit limit recommendations balancing risk and revenue optimization.

**Acceptance Criteria:**
- [ ] Optimization model developed
- [ ] Risk-revenue trade-off calibrated
- [ ] A/B testing framework integrated
- [ ] Impact measurement configured
- [ ] Documentation completed

**Technical Notes:**
- Use constrained optimization
- Implement revenue simulation
- Configure risk appetite constraints"""),

        ("Implement behavioral scoring for existing customers",
         """**User Story:**
As a Data Scientist, I need payment behavior scoring for portfolio monitoring with early warning indicators for delinquency.

**Acceptance Criteria:**
- [ ] Behavioral score developed
- [ ] Early warning indicators defined
- [ ] Integration with collections workflow
- [ ] Monthly refresh automated
- [ ] Performance tracking configured

**Technical Notes:**
- Use rolling 6-month behavior window
- Implement score deterioration tracking
- Configure trigger-based alerts"""),

        ("Create loan pricing engine with risk-based pricing",
         """**User Story:**
As a Backend Engineer, I need a dynamic pricing engine based on credit risk, cost of funds, and competitive positioning.

**Acceptance Criteria:**
- [ ] Pricing engine deployed
- [ ] Risk-based pricing implemented
- [ ] Competitive rate integration
- [ ] Pricing approval workflow
- [ ] Audit trail for all prices

**Technical Notes:**
- Implement pricing waterfall logic
- Support exception pricing workflow
- Configure margin targets by segment"""),

        ("Build collections propensity model",
         """**User Story:**
As a Data Scientist, I need to predict likelihood of self-cure vs requiring collections intervention for efficient resource allocation.

**Acceptance Criteria:**
- [ ] Propensity model developed
- [ ] Self-cure prediction accurate
- [ ] Collections prioritization implemented
- [ ] Integration with dialer system
- [ ] Performance metrics tracked

**Technical Notes:**
- Use survival analysis for cure prediction
- Implement treatment effect estimation
- Configure contact strategy optimization"""),
    ],

    "AML": [
        ("Implement transaction monitoring rule engine",
         """**User Story:**
As a Compliance Engineer, I need a configurable rule-based system for suspicious transaction detection supporting 200+ predefined scenarios.

**Acceptance Criteria:**
- [ ] Rule engine framework deployed
- [ ] 200+ scenarios implemented
- [ ] Rule tuning interface created
- [ ] Alert generation automated
- [ ] Performance benchmarks met

**Technical Notes:**
- Use complex event processing (CEP)
- Implement rule versioning
- Configure below-the-line monitoring"""),

        ("Build network analysis for money laundering detection",
         """**User Story:**
As a Data Scientist, I need graph analytics to identify suspicious money flow patterns and structuring behavior across accounts.

**Acceptance Criteria:**
- [ ] Graph database deployed
- [ ] Flow analysis algorithms implemented
- [ ] Structuring detection configured
- [ ] Visualization for investigators
- [ ] Performance optimized for scale

**Technical Notes:**
- Use PageRank for hub detection
- Implement cycle detection algorithms
- Configure incremental graph updates"""),

        ("Create customer risk rating model",
         """**User Story:**
As a Compliance Engineer, I need an automated CRR based on customer profile, transaction behavior, and external risk factors.

**Acceptance Criteria:**
- [ ] CRR model implemented
- [ ] Risk factors weighted properly
- [ ] Periodic refresh automated
- [ ] Override workflow configured
- [ ] Audit trail maintained

**Technical Notes:**
- Implement weighted scoring approach
- Support manual risk overrides
- Configure enhanced due diligence triggers"""),

        ("Implement sanctions screening service",
         """**User Story:**
As a Compliance Engineer, I need real-time screening against OFAC, EU, UN sanctions lists with fuzzy name matching capability.

**Acceptance Criteria:**
- [ ] Screening service deployed
- [ ] All major lists integrated
- [ ] Fuzzy matching implemented
- [ ] <500ms screening latency
- [ ] False positive rate < 2%

**Technical Notes:**
- Use phonetic matching (Soundex, Metaphone)
- Implement Jaro-Winkler similarity
- Configure daily list updates"""),

        ("Build SAR auto-narrative generation",
         """**User Story:**
As a Compliance Engineer, I need LLM-assisted generation of SAR narratives from investigation findings to reduce analyst time by 50%.

**Acceptance Criteria:**
- [ ] Narrative generation implemented
- [ ] Template library created
- [ ] Analyst review workflow configured
- [ ] 50% time reduction achieved
- [ ] Compliance validation completed

**Technical Notes:**
- Use fine-tuned LLM for financial domain
- Implement human-in-the-loop review
- Configure quality scoring"""),

        ("Create CTR automated filing system",
         """**User Story:**
As a Compliance Engineer, I need automated Currency Transaction Report generation and FinCEN filing for transactions >$10K.

**Acceptance Criteria:**
- [ ] CTR generation automated
- [ ] FinCEN BSA E-Filing integrated
- [ ] Batch filing capability
- [ ] Zero missed filings
- [ ] Audit trail maintained

**Technical Notes:**
- Implement aggregation rules per customer/day
- Configure filing schedule
- Handle amendments and corrections"""),

        ("Implement PEP and adverse media screening",
         """**User Story:**
As a Compliance Engineer, I need automated screening against PEP databases and adverse media sources with daily refresh cycle.

**Acceptance Criteria:**
- [ ] PEP database integrated
- [ ] Adverse media screening implemented
- [ ] Daily refresh automated
- [ ] Alert workflow configured
- [ ] Match review UI created

**Technical Notes:**
- Integrate with Dow Jones, World-Check
- Implement relevance scoring for media
- Configure case creation workflow"""),

        ("Build correspondent banking due diligence module",
         """**User Story:**
As a Compliance Engineer, I need enhanced due diligence for correspondent banking relationships with nested risk assessment.

**Acceptance Criteria:**
- [ ] EDD questionnaire implemented
- [ ] Nested risk assessment configured
- [ ] Periodic review scheduling
- [ ] Risk rating calculation
- [ ] Documentation repository created

**Technical Notes:**
- Implement Wolfsberg questionnaire
- Configure downstream correspondent risk
- Support relationship-level risk aggregation"""),

        ("Create transaction structuring detection algorithm",
         """**User Story:**
As a Data Scientist, I need to detect intentional structuring to avoid reporting thresholds with multi-day pattern analysis.

**Acceptance Criteria:**
- [ ] Detection algorithm implemented
- [ ] Multi-day patterns analyzed
- [ ] False positive rate acceptable
- [ ] Alert generation automated
- [ ] Investigation support tools created

**Technical Notes:**
- Implement rolling window analysis
- Use clustering for pattern detection
- Configure threshold proximity alerts"""),

        ("Implement geographic risk scoring",
         """**User Story:**
As a Compliance Engineer, I need country and region risk scoring based on FATF mutual evaluations and Transparency International data.

**Acceptance Criteria:**
- [ ] Risk scoring implemented
- [ ] All countries covered
- [ ] Quarterly refresh automated
- [ ] Integration with transaction monitoring
- [ ] Override capability configured

**Technical Notes:**
- Weight multiple risk indices
- Implement sub-national risk where available
- Configure routing restrictions for high-risk"""),
    ],

    "KYC": [
        ("Build document OCR and extraction pipeline",
         """**User Story:**
As an ML Engineer, I need to extract data from ID documents (passport, driver license) using computer vision with >99% accuracy.

**Acceptance Criteria:**
- [ ] OCR pipeline deployed
- [ ] 99% accuracy achieved
- [ ] All document types supported
- [ ] Processing latency < 5 seconds
- [ ] Error handling implemented

**Technical Notes:**
- Use Tesseract with custom training
- Implement document type detection
- Configure quality scoring"""),

        ("Implement liveness detection for identity verification",
         """**User Story:**
As an ML Engineer, I need biometric liveness check to prevent spoofing with video selfie verification integration.

**Acceptance Criteria:**
- [ ] Liveness detection deployed
- [ ] Spoof attack prevention validated
- [ ] Video selfie capture implemented
- [ ] Mobile SDK provided
- [ ] Performance metrics tracked

**Technical Notes:**
- Use 3D depth analysis where available
- Implement challenge-response for liveness
- Configure anti-replay protection"""),

        ("Create identity matching and deduplication service",
         """**User Story:**
As a Backend Engineer, I need to match customer identities across systems and detect duplicate accounts and identity theft.

**Acceptance Criteria:**
- [ ] Matching service deployed
- [ ] Cross-system deduplication
- [ ] Identity theft detection
- [ ] Match scoring implemented
- [ ] Investigation workflow configured

**Technical Notes:**
- Use probabilistic matching
- Implement blocking for performance
- Configure match thresholds"""),

        ("Build beneficial ownership verification system",
         """**User Story:**
As a Compliance Engineer, I need to verify Ultimate Beneficial Owners for corporate customers with integration to corporate registry databases.

**Acceptance Criteria:**
- [ ] UBO verification implemented
- [ ] Corporate registry integration
- [ ] Ownership chain visualization
- [ ] 25% threshold detection
- [ ] Periodic refresh configured

**Technical Notes:**
- Integrate with multiple registries
- Handle complex ownership structures
- Configure PEP/sanctions screening for UBOs"""),

        ("Implement risk-based customer due diligence workflow",
         """**User Story:**
As a Product Manager, I need automated CDD/EDD workflow based on customer risk profile with document collection automation.

**Acceptance Criteria:**
- [ ] Workflow engine implemented
- [ ] Risk-based routing configured
- [ ] Document collection automated
- [ ] SLA tracking enabled
- [ ] Escalation rules defined

**Technical Notes:**
- Implement state machine for workflow
- Configure parallel document collection
- Support manual intervention points"""),

        ("Create customer 360 profile aggregation",
         """**User Story:**
As a Backend Engineer, I need a unified customer view aggregating data from multiple sources with real-time profile updates.

**Acceptance Criteria:**
- [ ] Profile aggregation implemented
- [ ] All data sources integrated
- [ ] Real-time updates configured
- [ ] API for profile access
- [ ] Privacy controls implemented

**Technical Notes:**
- Use event-driven architecture
- Implement data quality scoring
- Configure consent management"""),

        ("Build automated document validation service",
         """**User Story:**
As an ML Engineer, I need to detect fraudulent or tampered documents using ML with integration to document verification APIs.

**Acceptance Criteria:**
- [ ] Validation service deployed
- [ ] Tampering detection implemented
- [ ] External API integration
- [ ] Confidence scoring
- [ ] Manual review queue

**Technical Notes:**
- Train model on known fraud samples
- Implement metadata analysis
- Configure threshold for manual review"""),

        ("Implement customer re-verification workflows",
         """**User Story:**
As a Compliance Engineer, I need periodic review workflows for high-risk customers with automated triggers based on risk events.

**Acceptance Criteria:**
- [ ] Re-verification workflow implemented
- [ ] Risk-based scheduling configured
- [ ] Event-triggered reviews
- [ ] Customer communication automated
- [ ] Compliance tracking enabled

**Technical Notes:**
- Implement reminder escalation
- Configure risk event triggers
- Support partial re-verification"""),
    ],

    "Data Platform": [
        ("Build real-time transaction ingestion pipeline",
         """**User Story:**
As a Data Engineer, I need Kafka-based ingestion for transaction events handling 1M events/minute peak throughput.

**Acceptance Criteria:**
- [ ] Ingestion pipeline deployed
- [ ] 1M events/minute throughput achieved
- [ ] Data validation implemented
- [ ] Dead letter queue configured
- [ ] Monitoring dashboards created

**Technical Notes:**
- Use Kafka Connect for sources
- Implement schema registry
- Configure exactly-once semantics"""),

        ("Implement feature store with Feast",
         """**User Story:**
As an ML Engineer, I need a feature store for ML feature management supporting both batch and real-time features.

**Acceptance Criteria:**
- [ ] Feast deployed and configured
- [ ] Batch features registered
- [ ] Real-time features serving
- [ ] Feature lineage tracked
- [ ] Documentation completed

**Technical Notes:**
- Use Redis for online store
- Configure BigQuery for offline store
- Implement feature validation"""),

        ("Create data quality monitoring framework",
         """**User Story:**
As a Data Engineer, I need automated data quality checks with Great Expectations alerting on schema drift and quality issues.

**Acceptance Criteria:**
- [ ] Great Expectations integrated
- [ ] Quality expectations defined
- [ ] Alerting configured
- [ ] Quality dashboard created
- [ ] Remediation workflow defined

**Technical Notes:**
- Implement data profiling
- Configure anomaly detection
- Support custom expectations"""),

        ("Build historical data backfill pipeline",
         """**User Story:**
As a Data Engineer, I need batch processing for historical data migration supporting incremental and full refresh modes.

**Acceptance Criteria:**
- [ ] Backfill pipeline implemented
- [ ] Incremental mode supported
- [ ] Full refresh capability
- [ ] Progress tracking enabled
- [ ] Error recovery implemented

**Technical Notes:**
- Use Spark for large-scale processing
- Implement checkpointing
- Configure parallelism tuning"""),

        ("Implement data lineage tracking with Apache Atlas",
         """**User Story:**
As a Data Engineer, I need end-to-end data lineage from source to ML models supporting compliance audit requirements.

**Acceptance Criteria:**
- [ ] Apache Atlas deployed
- [ ] Lineage capture automated
- [ ] Impact analysis enabled
- [ ] Compliance reports generated
- [ ] UI for exploration

**Technical Notes:**
- Integrate with Kafka, Spark, Airflow
- Implement classification tags
- Configure data governance policies"""),

        ("Create real-time feature computation engine",
         """**User Story:**
As a Data Engineer, I need streaming feature computation for fraud scoring supporting windowed aggregations (5min, 1hr, 24hr).

**Acceptance Criteria:**
- [ ] Streaming computation deployed
- [ ] Multiple window sizes supported
- [ ] Feature store integration
- [ ] Latency < 1 second
- [ ] Monitoring configured

**Technical Notes:**
- Use Flink for streaming
- Implement session windows
- Configure state management"""),

        ("Build data catalog and discovery platform",
         """**User Story:**
As a Data Engineer, I need self-service data discovery with metadata management integrating with data tools.

**Acceptance Criteria:**
- [ ] Data catalog deployed
- [ ] Metadata harvesting automated
- [ ] Search and discovery working
- [ ] Data ownership tracked
- [ ] Documentation integrated

**Technical Notes:**
- Use DataHub or similar
- Implement automated profiling
- Configure access policies"""),

        ("Implement CDC pipeline for database changes",
         """**User Story:**
As a Data Engineer, I need Debezium-based change data capture for real-time data synchronization from transactional databases.

**Acceptance Criteria:**
- [ ] Debezium deployed
- [ ] All source databases connected
- [ ] Schema evolution handled
- [ ] Latency < 5 seconds
- [ ] Monitoring configured

**Technical Notes:**
- Use Kafka Connect with Debezium
- Implement schema registry
- Configure exactly-once delivery"""),

        ("Create anonymization pipeline for ML training",
         """**User Story:**
As a Data Engineer, I need PII anonymization and synthetic data generation for model development environments.

**Acceptance Criteria:**
- [ ] Anonymization pipeline deployed
- [ ] PII detection automated
- [ ] Synthetic data generation working
- [ ] Referential integrity maintained
- [ ] Compliance validation completed

**Technical Notes:**
- Use differential privacy where applicable
- Implement format-preserving encryption
- Configure synthetic data quality metrics"""),

        ("Build data retention and archival system",
         """**User Story:**
As a Data Engineer, I need automated data lifecycle management complying with 7-year retention requirements.

**Acceptance Criteria:**
- [ ] Retention policies implemented
- [ ] Archival to cold storage automated
- [ ] 7-year retention validated
- [ ] Restore procedures documented
- [ ] Compliance reports generated

**Technical Notes:**
- Use S3 Glacier for cold storage
- Implement legal hold capability
- Configure deletion with audit trail"""),
    ],

    "Compliance": [
        ("Build automated regulatory report generation",
         """**User Story:**
As a Compliance Engineer, I need to generate FFIEC, SEC, FINRA required reports with scheduled and on-demand generation.

**Acceptance Criteria:**
- [ ] Report templates implemented
- [ ] Scheduling configured
- [ ] On-demand generation working
- [ ] Validation checks included
- [ ] Delivery automated

**Technical Notes:**
- Implement report versioning
- Configure data extraction jobs
- Support multiple output formats"""),

        ("Implement audit trail and access logging",
         """**User Story:**
As a Compliance Engineer, I need comprehensive audit logging for all data access and model decisions with tamper-evident logs.

**Acceptance Criteria:**
- [ ] Audit logging implemented
- [ ] All access tracked
- [ ] Tamper-evident storage
- [ ] Query interface for auditors
- [ ] Retention compliance met

**Technical Notes:**
- Use append-only storage
- Implement log integrity hashing
- Configure WORM compliance"""),

        ("Create model risk management documentation system",
         """**User Story:**
As a Compliance Engineer, I need automated model documentation for SR 11-7 compliance with model inventory and validation tracking.

**Acceptance Criteria:**
- [ ] Documentation templates created
- [ ] Model inventory maintained
- [ ] Validation tracking implemented
- [ ] Approval workflow configured
- [ ] Compliance reports generated

**Technical Notes:**
- Implement model tiering
- Configure validation scheduling
- Support finding remediation tracking"""),

        ("Build GDPR/CCPA data subject request handler",
         """**User Story:**
As a Compliance Engineer, I need automated DSR processing including access, deletion, and portability with 30-day SLA.

**Acceptance Criteria:**
- [ ] DSR portal implemented
- [ ] All request types supported
- [ ] 30-day SLA tracked
- [ ] Identity verification included
- [ ] Audit trail maintained

**Technical Notes:**
- Implement request queue management
- Configure data discovery automation
- Support partial deletion scenarios"""),

        ("Implement Basel III capital calculation engine",
         """**User Story:**
As a Risk Analyst, I need risk-weighted asset calculation for regulatory capital supporting standardized and IRB approaches.

**Acceptance Criteria:**
- [ ] RWA calculation implemented
- [ ] Standardized approach supported
- [ ] IRB approach supported
- [ ] Regulatory reports generated
- [ ] Validation tests completed

**Technical Notes:**
- Implement asset class mapping
- Configure credit conversion factors
- Support multiple jurisdictions"""),

        ("Create fair lending analysis and monitoring",
         """**User Story:**
As a Compliance Engineer, I need automated fair lending testing using regression analysis with HMDA and CRA compliance reporting.

**Acceptance Criteria:**
- [ ] Fair lending tests automated
- [ ] Regression analysis implemented
- [ ] HMDA reporting configured
- [ ] CRA data collection automated
- [ ] Disparity alerting enabled

**Technical Notes:**
- Implement matched-pair analysis
- Configure protected class monitoring
- Support exception tracking"""),

        ("Build SOX compliance evidence collection",
         """**User Story:**
As a Compliance Engineer, I need automated control evidence gathering for SOX audits with integration to GRC platform.

**Acceptance Criteria:**
- [ ] Evidence collection automated
- [ ] Control testing supported
- [ ] GRC integration completed
- [ ] Deficiency tracking enabled
- [ ] Audit documentation generated

**Technical Notes:**
- Implement control mapping
- Configure evidence scheduling
- Support remediation workflow"""),

        ("Implement model validation test suite",
         """**User Story:**
As a Compliance Engineer, I need automated model validation tests for performance, stability, and bias with quarterly validation cadence.

**Acceptance Criteria:**
- [ ] Validation tests implemented
- [ ] Performance metrics tracked
- [ ] Stability testing automated
- [ ] Bias detection included
- [ ] Validation reports generated

**Technical Notes:**
- Implement PSI and CSI tests
- Configure sensitivity analysis
- Support champion/challenger comparison"""),

        ("Create compliance alert and escalation system",
         """**User Story:**
As a Compliance Engineer, I need automated compliance monitoring with escalation workflows integrated with case management.

**Acceptance Criteria:**
- [ ] Alert generation automated
- [ ] Escalation rules configured
- [ ] Case management integrated
- [ ] SLA tracking enabled
- [ ] Reporting dashboards created

**Technical Notes:**
- Implement alert prioritization
- Configure notification channels
- Support bulk case actions"""),
    ],

    "MLOps": [
        ("Build ML model registry with versioning",
         """**User Story:**
As an ML Engineer, I need an MLflow-based model registry with version control, staging, and production promotion workflows.

**Acceptance Criteria:**
- [ ] MLflow registry deployed
- [ ] Versioning implemented
- [ ] Staging environment configured
- [ ] Promotion workflow defined
- [ ] API access enabled

**Technical Notes:**
- Configure artifact storage
- Implement model metadata tracking
- Support model comparison"""),

        ("Implement model drift detection service",
         """**User Story:**
As an ML Engineer, I need statistical tests for data drift and concept drift with automated alerts when drift exceeds thresholds.

**Acceptance Criteria:**
- [ ] Drift detection implemented
- [ ] Data drift monitored
- [ ] Concept drift monitored
- [ ] Alerting configured
- [ ] Dashboard created

**Technical Notes:**
- Implement KS test, PSI, JS divergence
- Configure reference dataset management
- Support custom drift metrics"""),

        ("Create A/B testing framework for ML models",
         """**User Story:**
As an ML Engineer, I need shadow mode deployment and champion/challenger testing with statistical significance calculation.

**Acceptance Criteria:**
- [ ] A/B framework deployed
- [ ] Shadow mode supported
- [ ] Traffic splitting working
- [ ] Statistical tests implemented
- [ ] Results dashboard created

**Technical Notes:**
- Implement multi-armed bandit option
- Configure minimum sample sizes
- Support early stopping rules"""),

        ("Build automated model retraining pipeline",
         """**User Story:**
As an ML Engineer, I need scheduled and triggered retraining based on performance degradation with human-in-the-loop approval.

**Acceptance Criteria:**
- [ ] Retraining pipeline implemented
- [ ] Scheduled triggers configured
- [ ] Performance-based triggers working
- [ ] Approval workflow integrated
- [ ] Monitoring enabled

**Technical Notes:**
- Use Kubeflow Pipelines or similar
- Implement data versioning
- Configure rollback capability"""),

        ("Implement feature importance monitoring",
         """**User Story:**
As an ML Engineer, I need to track feature importance stability over time with alerts on significant distribution changes.

**Acceptance Criteria:**
- [ ] Importance tracking implemented
- [ ] Distribution monitoring configured
- [ ] Alerting on significant changes
- [ ] Historical comparison enabled
- [ ] Documentation automated

**Technical Notes:**
- Track SHAP values over time
- Implement feature correlation monitoring
- Configure sensitivity to changes"""),

        ("Create model performance dashboard",
         """**User Story:**
As an ML Engineer, I need real-time model metrics visualization including KS statistic, PSI, and Gini coefficient tracking.

**Acceptance Criteria:**
- [ ] Dashboard implemented
- [ ] Real-time metrics displayed
- [ ] Historical trends shown
- [ ] Alerting integrated
- [ ] Export capability added

**Technical Notes:**
- Use Grafana for visualization
- Configure metric aggregation
- Support model comparison view"""),

        ("Build model serving infrastructure with Seldon",
         """**User Story:**
As an ML Engineer, I need Kubernetes-native model serving with autoscaling supporting multi-model endpoints.

**Acceptance Criteria:**
- [ ] Seldon Core deployed
- [ ] Autoscaling configured
- [ ] Multi-model endpoints working
- [ ] Canary deployments supported
- [ ] Monitoring integrated

**Technical Notes:**
- Configure resource limits
- Implement request batching
- Support A/B routing"""),

        ("Implement batch prediction pipeline",
         """**User Story:**
As an ML Engineer, I need scheduled batch scoring for portfolio-level predictions supporting large-scale inference.

**Acceptance Criteria:**
- [ ] Batch pipeline implemented
- [ ] Scheduling configured
- [ ] Large-scale inference working
- [ ] Output validation enabled
- [ ] Monitoring configured

**Technical Notes:**
- Use Spark for distributed inference
- Implement checkpointing
- Configure output partitioning"""),

        ("Create model fairness monitoring system",
         """**User Story:**
As an ML Engineer, I need continuous fairness monitoring across protected classes with bias detection and alerting.

**Acceptance Criteria:**
- [ ] Fairness metrics tracked
- [ ] Protected classes monitored
- [ ] Bias alerting configured
- [ ] Remediation workflow defined
- [ ] Compliance reports generated

**Technical Notes:**
- Implement demographic parity, equalized odds
- Configure intersectional analysis
- Support counterfactual fairness"""),
    ],

    "Integrations": [
        ("Build REST API for fraud scoring service",
         """**User Story:**
As a Backend Engineer, I need an OpenAPI 3.0 compliant API for real-time fraud scores with rate limiting and authentication.

**Acceptance Criteria:**
- [ ] API implemented and deployed
- [ ] OpenAPI spec documented
- [ ] Rate limiting configured
- [ ] Authentication working
- [ ] SDK generated

**Technical Notes:**
- Use FastAPI for implementation
- Configure OAuth2/API key auth
- Implement request validation"""),

        ("Implement webhook delivery system",
         """**User Story:**
As a Backend Engineer, I need reliable webhook delivery with retry logic supporting multiple event types and filtering.

**Acceptance Criteria:**
- [ ] Webhook system deployed
- [ ] Retry logic implemented
- [ ] Event filtering supported
- [ ] Delivery dashboard created
- [ ] Failure alerting configured

**Technical Notes:**
- Use exponential backoff
- Implement idempotency keys
- Configure dead letter handling"""),

        ("Create banking core integration adapter",
         """**User Story:**
As a Backend Engineer, I need integration with FIS, Fiserv, Jack Henry core banking systems supporting ISO 8583 messages.

**Acceptance Criteria:**
- [ ] Adapter framework implemented
- [ ] FIS integration completed
- [ ] Fiserv integration completed
- [ ] ISO 8583 parsing working
- [ ] Error handling robust

**Technical Notes:**
- Implement message transformation
- Configure connection pooling
- Support multiple message versions"""),

        ("Build payment network integration (Visa/Mastercard)",
         """**User Story:**
As a Backend Engineer, I need real-time authorization and fraud data exchange with payment networks supporting network risk scores.

**Acceptance Criteria:**
- [ ] Visa integration completed
- [ ] Mastercard integration completed
- [ ] Real-time authorization working
- [ ] Risk score exchange enabled
- [ ] Certification completed

**Technical Notes:**
- Implement VTS, MDES integration
- Configure secure key management
- Support fallback processing"""),

        ("Implement credit bureau integration",
         """**User Story:**
As a Backend Engineer, I need pull and push integrations with Experian, Equifax, TransUnion supporting soft and hard inquiries.

**Acceptance Criteria:**
- [ ] All three bureaus integrated
- [ ] Soft inquiry working
- [ ] Hard inquiry working
- [ ] Data parsing implemented
- [ ] Error handling complete

**Technical Notes:**
- Implement bureau-specific formats
- Configure inquiry routing
- Support batch and real-time"""),

        ("Create SWIFT/FedWire payment integration",
         """**User Story:**
As a Backend Engineer, I need wire transfer processing integration supporting MT message parsing and generation.

**Acceptance Criteria:**
- [ ] SWIFT integration completed
- [ ] FedWire integration completed
- [ ] MT message parsing working
- [ ] Message generation implemented
- [ ] Compliance checks included

**Technical Notes:**
- Implement MT103, MT202 parsing
- Configure message validation
- Support sanctions screening"""),

        ("Build third-party data enrichment connectors",
         """**User Story:**
As a Backend Engineer, I need integration with LexisNexis, Socure, Plaid for identity and transaction enrichment.

**Acceptance Criteria:**
- [ ] LexisNexis integration completed
- [ ] Socure integration completed
- [ ] Plaid integration completed
- [ ] Data mapping implemented
- [ ] Caching configured

**Technical Notes:**
- Implement async enrichment
- Configure fallback sources
- Support partial enrichment"""),

        ("Implement client SDK for Python/Java/Node.js",
         """**User Story:**
As a Backend Engineer, I need client libraries for API integration with code samples and comprehensive documentation.

**Acceptance Criteria:**
- [ ] Python SDK implemented
- [ ] Java SDK implemented
- [ ] Node.js SDK implemented
- [ ] Documentation complete
- [ ] Examples provided

**Technical Notes:**
- Generate from OpenAPI spec
- Implement retry logic in SDKs
- Configure async support"""),
    ],

    "Security": [
        ("Implement data encryption at rest with KMS",
         """**User Story:**
As a Security Engineer, I need AES-256 encryption for all sensitive data with key rotation and management using cloud KMS.

**Acceptance Criteria:**
- [ ] Encryption implemented
- [ ] Key rotation configured
- [ ] KMS integration complete
- [ ] Audit logging enabled
- [ ] Documentation completed

**Technical Notes:**
- Use envelope encryption
- Configure automatic key rotation
- Implement key access policies"""),

        ("Build mTLS for service-to-service communication",
         """**User Story:**
As a Security Engineer, I need certificate management and mutual TLS for internal services with cert-manager integration.

**Acceptance Criteria:**
- [ ] mTLS configured
- [ ] cert-manager deployed
- [ ] Certificate rotation automated
- [ ] Monitoring enabled
- [ ] Troubleshooting guide created

**Technical Notes:**
- Use Istio for mTLS enforcement
- Configure certificate lifetimes
- Implement SPIFFE/SPIRE"""),

        ("Create RBAC and ABAC access control system",
         """**User Story:**
As a Security Engineer, I need fine-grained access control with role and attribute-based policies using Keycloak integration.

**Acceptance Criteria:**
- [ ] RBAC implemented
- [ ] ABAC policies configured
- [ ] Keycloak integrated
- [ ] Policy management UI created
- [ ] Audit logging enabled

**Technical Notes:**
- Implement OPA for policy decisions
- Configure policy versioning
- Support dynamic policy updates"""),

        ("Implement secrets rotation automation",
         """**User Story:**
As a Security Engineer, I need automated rotation for database credentials, API keys, and certificates with zero-downtime rotation.

**Acceptance Criteria:**
- [ ] Rotation automation implemented
- [ ] Database credentials rotating
- [ ] API keys rotating
- [ ] Zero-downtime validated
- [ ] Alerting configured

**Technical Notes:**
- Use Vault for rotation management
- Implement gradual credential rollover
- Configure rotation schedules"""),

        ("Build security event monitoring and SIEM integration",
         """**User Story:**
As a Security Engineer, I need security event aggregation and correlation with integration to Splunk/Elastic SIEM.

**Acceptance Criteria:**
- [ ] Event collection implemented
- [ ] SIEM integration complete
- [ ] Correlation rules configured
- [ ] Alerting enabled
- [ ] Investigation runbooks created

**Technical Notes:**
- Implement log normalization
- Configure threat intelligence feeds
- Support custom detection rules"""),

        ("Create penetration testing automation suite",
         """**User Story:**
As a Security Engineer, I need automated security scanning in CI/CD with OWASP ZAP and Burp Suite integration.

**Acceptance Criteria:**
- [ ] Automated scanning implemented
- [ ] CI/CD integration complete
- [ ] OWASP ZAP configured
- [ ] Vulnerability tracking enabled
- [ ] Remediation workflow defined

**Technical Notes:**
- Configure scan profiles
- Implement false positive management
- Support compliance scanning"""),

        ("Implement DDoS protection and WAF rules",
         """**User Story:**
As a Security Engineer, I need Cloudflare/AWS WAF configuration with custom rules for financial API protection.

**Acceptance Criteria:**
- [ ] WAF deployed
- [ ] DDoS protection enabled
- [ ] Custom rules configured
- [ ] Rate limiting implemented
- [ ] Monitoring dashboards created

**Technical Notes:**
- Configure geographic restrictions
- Implement bot protection
- Support custom threat signatures"""),

        ("Build data masking for non-production environments",
         """**User Story:**
As a Security Engineer, I need dynamic data masking for PII in development and testing environments.

**Acceptance Criteria:**
- [ ] Masking implemented
- [ ] All PII covered
- [ ] Format preservation working
- [ ] Referential integrity maintained
- [ ] Compliance validated

**Technical Notes:**
- Implement deterministic masking
- Configure masking policies
- Support selective unmasking"""),

        ("Create SOC2 compliance evidence automation",
         """**User Story:**
As a Security Engineer, I need automated evidence collection for SOC2 Type II audit with continuous compliance monitoring.

**Acceptance Criteria:**
- [ ] Evidence collection automated
- [ ] Control mapping complete
- [ ] Continuous monitoring enabled
- [ ] Gap tracking implemented
- [ ] Audit documentation generated

**Technical Notes:**
- Map controls to evidence
- Configure collection scheduling
- Support exception management"""),
    ],

    "Analytics": [
        ("Build real-time fraud analytics dashboard",
         """**User Story:**
As a Product Manager, I need an executive dashboard with fraud KPIs including detection rate, false positive rate, and loss prevention.

**Acceptance Criteria:**
- [ ] Dashboard implemented
- [ ] Real-time updates working
- [ ] KPIs visualized
- [ ] Drill-down enabled
- [ ] Export capability added

**Technical Notes:**
- Use Grafana or Looker
- Configure real-time streaming
- Support date range filtering"""),

        ("Create portfolio risk monitoring views",
         """**User Story:**
As a Risk Analyst, I need portfolio-level risk metrics with drill-down to individual accounts and concentration analysis.

**Acceptance Criteria:**
- [ ] Risk views implemented
- [ ] Drill-down working
- [ ] Concentration analysis included
- [ ] Trend visualization enabled
- [ ] Alerting configured

**Technical Notes:**
- Implement hierarchical aggregation
- Configure risk segmentation
- Support scenario comparison"""),

        ("Implement self-service analytics with Looker",
         """**User Story:**
As a Product Manager, I need business user analytics with predefined dimensions and measures with row-level security.

**Acceptance Criteria:**
- [ ] Looker deployed
- [ ] LookML models created
- [ ] Row-level security implemented
- [ ] Training documentation created
- [ ] Support process defined

**Technical Notes:**
- Define semantic layer
- Configure user groups
- Implement data governance"""),

        ("Build regulatory reporting dashboard",
         """**User Story:**
As a Compliance Engineer, I need a compliance status dashboard with upcoming deadlines and report status tracking.

**Acceptance Criteria:**
- [ ] Dashboard implemented
- [ ] Deadline tracking enabled
- [ ] Report status visible
- [ ] Alerting configured
- [ ] Historical view available

**Technical Notes:**
- Configure calendar integration
- Implement status workflow
- Support multi-jurisdiction"""),

        ("Create operational metrics and SLA monitoring",
         """**User Story:**
As an SRE, I need a service health dashboard with latency, error rates, and SLA compliance tracking.

**Acceptance Criteria:**
- [ ] Dashboard implemented
- [ ] All services covered
- [ ] SLA tracking enabled
- [ ] Alerting integrated
- [ ] Historical trends shown

**Technical Notes:**
- Use Grafana for SLO dashboards
- Configure burn rate alerts
- Support error budget tracking"""),

        ("Implement anomaly detection for business metrics",
         """**User Story:**
As a Data Scientist, I need automated detection of unusual patterns in business KPIs with alerts on significant deviations.

**Acceptance Criteria:**
- [ ] Anomaly detection implemented
- [ ] Multiple metrics covered
- [ ] Alerting configured
- [ ] Investigation support
- [ ] False positive management

**Technical Notes:**
- Use statistical methods (Z-score, IQR)
- Implement seasonality handling
- Configure sensitivity tuning"""),

        ("Build customer segmentation analytics",
         """**User Story:**
As a Data Scientist, I need RFM analysis and customer clustering for risk and marketing insights.

**Acceptance Criteria:**
- [ ] RFM analysis implemented
- [ ] Clustering algorithms working
- [ ] Segment visualization
- [ ] Profiling reports created
- [ ] Integration with CRM

**Technical Notes:**
- Implement K-means clustering
- Configure segment refresh
- Support custom segmentation"""),
    ],

    "Quality": [
        ("Create end-to-end integration test suite",
         """**User Story:**
As a QA Engineer, I need automated E2E tests covering critical user journeys running on every deployment.

**Acceptance Criteria:**
- [ ] Test suite implemented
- [ ] Critical paths covered
- [ ] CI/CD integration complete
- [ ] Test reporting enabled
- [ ] Maintenance process defined

**Technical Notes:**
- Use Playwright or Cypress
- Implement test data management
- Configure parallel execution"""),

        ("Build load testing framework with k6",
         """**User Story:**
As a QA Engineer, I need performance testing for high-volume scenarios supporting 10K concurrent users.

**Acceptance Criteria:**
- [ ] k6 framework configured
- [ ] Load scenarios defined
- [ ] 10K concurrent users tested
- [ ] Results analysis automated
- [ ] Baseline established

**Technical Notes:**
- Configure realistic user scenarios
- Implement ramp-up patterns
- Support distributed execution"""),

        ("Implement chaos engineering tests",
         """**User Story:**
As an SRE, I need Chaos Monkey integration for resilience testing with scheduled failure injection in staging.

**Acceptance Criteria:**
- [ ] Chaos Monkey deployed
- [ ] Failure scenarios defined
- [ ] Scheduled tests configured
- [ ] Recovery validation automated
- [ ] Runbooks updated

**Technical Notes:**
- Start with simple failures
- Implement blast radius limits
- Configure automated rollback"""),

        ("Create regulatory validation test suite",
         """**User Story:**
As a QA Engineer, I need automated tests for regulatory requirements covering fair lending, model validation, and audit compliance.

**Acceptance Criteria:**
- [ ] Regulatory tests implemented
- [ ] Fair lending covered
- [ ] Model validation included
- [ ] Audit compliance tested
- [ ] Documentation generated

**Technical Notes:**
- Map tests to requirements
- Configure evidence collection
- Support exception tracking"""),

        ("Build API contract testing with Pact",
         """**User Story:**
As a QA Engineer, I need consumer-driven contract testing for API stability to prevent breaking changes.

**Acceptance Criteria:**
- [ ] Pact framework configured
- [ ] Consumer contracts defined
- [ ] Provider verification automated
- [ ] CI/CD integration complete
- [ ] Breaking change detection enabled

**Technical Notes:**
- Implement Pact Broker
- Configure versioning strategy
- Support pending pacts"""),

        ("Implement security testing automation",
         """**User Story:**
As a Security Engineer, I need SAST, DAST, and dependency scanning in CI/CD blocking deployments on critical findings.

**Acceptance Criteria:**
- [ ] SAST integrated
- [ ] DAST configured
- [ ] Dependency scanning enabled
- [ ] Blocking rules defined
- [ ] Remediation workflow created

**Technical Notes:**
- Use SonarQube for SAST
- Configure severity thresholds
- Implement exception process"""),

        ("Create data quality test framework",
         """**User Story:**
As a Data Engineer, I need automated data validation tests covering schema validation, referential integrity, and business rules.

**Acceptance Criteria:**
- [ ] Test framework implemented
- [ ] Schema validation included
- [ ] Referential integrity tested
- [ ] Business rules covered
- [ ] Alerting configured

**Technical Notes:**
- Use Great Expectations
- Implement data profiling
- Configure drift detection"""),

        ("Build model backtesting framework",
         """**User Story:**
As a Data Scientist, I need historical backtesting for ML models with out-of-time validation using proper data splits.

**Acceptance Criteria:**
- [ ] Backtesting framework implemented
- [ ] Time-based splits configured
- [ ] Multiple metrics tracked
- [ ] Comparison reports generated
- [ ] Automation enabled

**Technical Notes:**
- Implement walk-forward validation
- Configure feature leakage prevention
- Support multiple model comparison"""),
    ],
}

BUG_TEMPLATES = [
    ("Fraud model returning null scores for international transactions", "Critical", "Fraud Detection", "Model returns null instead of score for transactions with non-US merchant country codes. Affects approximately 15% of transactions."),
    ("Memory leak in Kafka consumer causing OOM crashes", "Critical", "Infrastructure", "Kafka consumer service crashes with OOM after ~12 hours of operation. Heap dump shows uncommitted offset tracking objects accumulating."),
    ("Credit score calculation incorrect for joint applications", "High", "Credit Risk", "Joint application scores are calculated using only primary applicant data. Co-applicant income and credit history not being factored correctly."),
    ("SAR report generation failing for transactions > $1M", "Critical", "AML", "SAR filing system throws overflow error for transaction amounts exceeding $1M. Affects high-value suspicious activity reporting."),
    ("Document OCR accuracy degraded after model update", "High", "KYC", "OCR accuracy dropped from 99.2% to 94.1% after model update. Particularly affecting driver license extraction."),
    ("Feature store serving stale features (>5 min lag)", "High", "Data Platform", "Real-time features showing 5-10 minute lag instead of target <1 minute. Affecting fraud scoring accuracy."),
    ("Audit log timestamps inconsistent across services", "Medium", "Compliance", "Timestamp format varies between services - some using UTC, others local time. Causes issues in audit trail reconstruction."),
    ("Model drift alert firing false positives", "Medium", "MLOps", "Drift detection alerting on weekends due to normal traffic pattern changes. Alert fatigue causing real drift to be missed."),
    ("API rate limiter not respecting tier limits", "High", "Integrations", "Partner tier limits not being enforced correctly. Premium partners hitting same rate limits as standard tier."),
    ("TLS certificate rotation causing service interruption", "Critical", "Security", "Automated certificate rotation causing 30-second service disruption. Clients not gracefully handling certificate change."),
    ("Dashboard loading timeout for large date ranges", "Medium", "Analytics", "Fraud analytics dashboard times out when selecting date ranges > 30 days. Query optimization needed."),
    ("Integration test flaky due to race condition", "Medium", "Quality", "E2E test for onboarding flow fails intermittently (~10% of runs) due to async operation timing."),
    ("PostgreSQL connection pool exhaustion under load", "Critical", "Infrastructure", "Connection pool saturates during peak hours causing query timeouts. Current pool size insufficient."),
    ("Gradient boosting model predictions differ between batch and real-time", "High", "Fraud Detection", "Same input produces different scores in batch vs real-time inference. Likely feature computation discrepancy."),
    ("SHAP explanations missing for 5% of decisions", "Medium", "Credit Risk", "Explainability module returning empty SHAP values for certain edge cases. Affects adverse action generation."),
    ("Sanctions screening returning false negatives for name variants", "Critical", "AML", "Name variant 'Muhammad' vs 'Mohammed' not matching correctly. Potential compliance exposure."),
    ("Liveness detection failing on low-light photos", "High", "KYC", "Liveness detection rejecting legitimate users in low-light conditions. Causing 8% increase in manual review."),
    ("Kafka lag increasing during peak hours", "High", "Data Platform", "Consumer lag growing to 50K messages during market open. Causing delayed fraud scoring."),
    ("GDPR deletion not propagating to all data stores", "Critical", "Compliance", "Data subject deletion requests not removing data from backup and archive systems."),
    ("A/B test traffic split not balanced", "Medium", "MLOps", "Traffic split showing 60/40 instead of configured 50/50. Statistical validity of test compromised."),
    ("Webhook delivery retries not exponential", "Low", "Integrations", "Webhook retry using fixed 30-second interval instead of exponential backoff. Causing unnecessary load on failing endpoints."),
    ("RBAC cache not invalidating on role changes", "High", "Security", "Role permission changes not taking effect until service restart. Users retaining revoked permissions."),
    ("Grafana dashboard not loading historical data", "Low", "Analytics", "Historical data queries timing out for periods > 7 days. Prometheus retention and query optimization needed."),
    ("Load test results inconsistent between runs", "Medium", "Quality", "Same load test scenario producing 20% variance in results. Environment or test configuration issue."),
    ("Redis cluster failover causing session loss", "Critical", "Infrastructure", "Redis sentinel failover causing active sessions to be invalidated. Users forced to re-authenticate."),
    ("Neural network fraud model latency exceeds SLA", "Critical", "Fraud Detection", "Deep learning model inference P99 latency at 180ms, exceeding 100ms SLA. GPU optimization needed."),
    ("ECL calculation rounding errors in large portfolios", "High", "Credit Risk", "Expected credit loss calculation showing cent-level rounding errors that accumulate to material differences in large portfolios."),
    ("CTR filing timestamp in wrong timezone", "High", "AML", "Currency Transaction Report showing transaction times in server timezone instead of transaction location timezone."),
    ("ID document extraction fails for new passport format", "High", "KYC", "New US passport design (2023) not being parsed correctly. MRZ extraction failing."),
    ("Data lineage tracking missing for CDC pipeline", "Medium", "Data Platform", "Debezium CDC pipeline not registering with Atlas lineage. Gap in data traceability."),
]

SUBTASK_TEMPLATES = [
    "Write unit tests for {component}",
    "Add logging and monitoring for {component}",
    "Create technical documentation for {component}",
    "Implement error handling and recovery for {component}",
    "Add configuration parameters for {component}",
    "Set up CI/CD pipeline integration",
    "Create Kubernetes deployment manifests",
    "Implement health check endpoints",
    "Add Prometheus metrics instrumentation",
    "Create Grafana dashboard panels",
    "Write integration tests",
    "Perform code review and address feedback",
    "Update API documentation",
    "Create operational runbook",
    "Add feature flags for gradual rollout",
    "Implement retry logic with exponential backoff",
    "Add input validation and sanitization",
    "Create database migration scripts",
    "Deploy to staging environment",
    "Perform security review",
    "Add rate limiting configuration",
    "Implement caching layer",
    "Create alerting rules and thresholds",
    "Write performance benchmarks",
    "Add audit logging for compliance",
    "Implement data validation rules",
    "Create smoke test suite",
    "Document API contracts",
    "Set up monitoring dashboards",
    "Perform load testing",
]

COMMENT_TEMPLATES_BY_STATUS = {
    "Requirement Analysis": [
        "Starting requirement analysis. Will document functional and non-functional requirements.",
        "Reviewed existing documentation. Need clarification on {topic} from product team.",
        "Scheduled meeting with stakeholders to gather detailed requirements.",
        "Initial requirements documented. Waiting for technical feasibility review.",
    ],
    "Requirement Review": [
        "Requirements review meeting scheduled for {date}. Inviting tech lead and product.",
        "Review feedback received. Updating requirements based on technical constraints.",
        "Requirements approved by product. Moving to ready for development.",
        "Minor clarifications needed on acceptance criteria. Following up with PM.",
    ],
    "Ready for Development": [
        "Ready for development. Waiting for sprint assignment.",
        "Picked up for Sprint {sprint_num}. Will start implementation tomorrow.",
        "Assigned to developer. Starting technical design.",
    ],
    "In Development": [
        "Started implementation. Estimated completion in {days} days.",
        "Making good progress. Core functionality complete, working on edge cases.",
        "Blocked by dependency on {ticket}. Reaching out to team.",
        "Implementation 80% complete. Writing unit tests now.",
        "Found edge case during implementation - {issue}. Addressing before code review.",
        "Code complete. Creating PR for review.",
    ],
    "In Code Review": [
        "PR #{pr_num} created. Requesting review from {reviewer}.",
        "Code review feedback received. Addressing {num} comments.",
        "Review comments addressed. Ready for re-review.",
        "Code review approved. Moving to testing.",
    ],
    "Ready for Testing": [
        "Ready for QA testing. Test cases documented in Confluence.",
        "Added to QA sprint backlog. Will be picked up in next test cycle.",
    ],
    "In Testing": [
        "QA testing started. Running functional test cases.",
        "Found {num} bugs during testing. Creating bug tickets.",
        "Regression testing complete. All test cases passing.",
        "Performance testing shows {metric} - within acceptable range.",
        "Testing complete. Ready for UAT.",
    ],
    "Ready for UAT": [
        "Deployed to UAT environment. Notifying business stakeholders.",
        "UAT test cases prepared. Scheduling session with business team.",
    ],
    "In UAT": [
        "UAT session completed. {num} items of feedback received.",
        "Addressing UAT feedback. Minor UI adjustments requested.",
        "UAT sign-off received from {stakeholder}. Ready for pre-production.",
    ],
    "Pre-Production": [
        "Deployed to pre-production. Running smoke tests.",
        "Pre-production validation complete. Scheduling production deployment.",
        "Change request submitted for production deployment window.",
    ],
    "Production Complete": [
        "Successfully deployed to production. Monitoring for issues.",
        "Production deployment verified. All health checks passing.",
        "Post-deployment monitoring complete. Closing ticket.",
    ],
    "Blocked": [
        "Blocked on {blocker}. Escalating to tech lead.",
        "Waiting for dependency from external team. ETA {days} days.",
        "Infrastructure issue blocking progress. DevOps team investigating.",
    ],
}

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def generate_id():
    return str(uuid.uuid4())[:8]

def random_date_in_sprint(sprint_num):
    sprint_start = PROJECT_START_DATE + timedelta(days=(sprint_num - 1) * SPRINT_DURATION_DAYS)
    random_day = random.randint(0, SPRINT_DURATION_DAYS - 1)
    random_hour = random.randint(8, 18)
    random_minute = random.randint(0, 59)
    return sprint_start + timedelta(days=random_day, hours=random_hour, minutes=random_minute)

def random_user_for_role(role_keywords):
    """Get a random user whose role matches any of the keywords."""
    candidates = [u for u in USERS if any(kw.lower() in u["role"].lower() or kw.lower() in u.get("role_type", "").lower() for kw in role_keywords)]
    if not candidates:
        candidates = USERS
    return random.choice(candidates)

def get_user_for_status(status):
    """Get an appropriate user for transitioning to a given status."""
    role_keywords = STATUS_ROLE_RESPONSIBILITY.get(status, ["Engineer"])
    return random_user_for_role(role_keywords)

def choose_weighted(items, weights):
    return random.choices(items, weights=weights, k=1)[0]

def format_datetime(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S.000+0000")

# ============================================================================
# GENERATORS
# ============================================================================

def generate_sprints():
    """Generate sprint definitions."""
    sprints = []
    for i in range(1, NUM_SPRINTS + 1):
        start_date = PROJECT_START_DATE + timedelta(days=(i - 1) * SPRINT_DURATION_DAYS)
        end_date = start_date + timedelta(days=SPRINT_DURATION_DAYS - 1)

        # Sprint goals based on phase
        if i <= 4:
            phase = "Foundation"
            goal = "Establish core infrastructure and initial platform capabilities"
        elif i <= 8:
            phase = "Core ML"
            goal = "Build and deploy core ML models for fraud and credit risk"
        elif i <= 13:
            phase = "Compliance"
            goal = "Implement AML, KYC, and regulatory compliance features"
        elif i <= 18:
            phase = "Integration"
            goal = "External integrations and API development"
        elif i <= 22:
            phase = "Hardening"
            goal = "Security hardening, performance optimization, and testing"
        else:
            phase = "Launch"
            goal = "Production readiness, monitoring, and launch preparation"

        sprints.append({
            "sprint_id": f"Sprint {i}",
            "sprint_name": f"FG Sprint {i} - {phase}",
            "start_date": format_datetime(start_date),
            "end_date": format_datetime(end_date),
            "phase": phase,
            "goal": goal,
            "planned_velocity": random.randint(40, 60),
        })
    return sprints

def generate_full_workflow_transitions(ticket, created_date, final_status, assignee):
    """Generate transitions through the full workflow to reach the final status."""
    transitions = []

    workflow_order = [
        "Open",
        "Requirement Analysis",
        "Requirement Review",
        "Ready for Development",
        "In Development",
        "In Code Review",
        "Ready for Testing",
        "In Testing",
        "Ready for UAT",
        "In UAT",
        "Pre-Production",
        "Production Complete",
    ]

    # Find where to stop in the workflow
    if final_status == "Blocked":
        # Blocked can happen at various stages
        stop_at = random.choice(["In Development", "In Code Review", "In Testing", "In UAT", "Pre-Production"])
        stop_index = workflow_order.index(stop_at)
    elif final_status in workflow_order:
        stop_index = workflow_order.index(final_status)
    else:
        stop_index = 0

    current_time = created_date
    prev_status = None

    for i, status in enumerate(workflow_order[:stop_index + 1]):
        if prev_status is not None:
            # Add some time between transitions
            hours_delta = random.randint(2, 72)
            current_time = current_time + timedelta(hours=hours_delta)

            # Get appropriate user for this transition
            transition_user = get_user_for_status(status)

            transitions.append({
                "ticket_key": ticket["key"],
                "from_status": prev_status,
                "to_status": status,
                "changed_by": transition_user["name"],
                "changed_at": format_datetime(current_time),
            })

        prev_status = status

    # If blocked, add transition to Blocked
    if final_status == "Blocked":
        current_time = current_time + timedelta(hours=random.randint(4, 24))
        transitions.append({
            "ticket_key": ticket["key"],
            "from_status": prev_status,
            "to_status": "Blocked",
            "changed_by": assignee,
            "changed_at": format_datetime(current_time),
        })

    return transitions, current_time

def generate_comments_for_ticket(ticket, created_date, status, min_comments=1, max_comments=5):
    """Generate realistic comments based on ticket status."""
    comments = []
    num_comments = random.randint(min_comments, max_comments)

    comment_time = created_date + timedelta(hours=random.randint(1, 4))

    # Get templates for current status
    status_templates = COMMENT_TEMPLATES_BY_STATUS.get(status, COMMENT_TEMPLATES_BY_STATUS.get("In Development", []))

    for i in range(num_comments):
        if status_templates:
            template = random.choice(status_templates)
        else:
            template = "Progress update: Working on implementation."

        # Fill in template variables
        body = template.format(
            topic="integration requirements",
            date="next Tuesday",
            sprint_num=random.randint(1, 26),
            days=random.randint(2, 7),
            ticket=f"{PROJECT_KEY}-{random.randint(1, 1000)}",
            issue="null pointer in edge case",
            pr_num=random.randint(100, 999),
            reviewer=random.choice([u["name"] for u in USERS]),
            num=random.randint(2, 8),
            metric=f"{random.uniform(95, 99.9):.1f}%",
            stakeholder=random.choice(["Sarah Chen", "Rajesh Kumar"]),
            blocker=f"{PROJECT_KEY}-{random.randint(1, 500)}",
        )

        # Author biased toward assignee
        author_candidates = [ticket["assignee"]] * 3 + [u["name"] for u in USERS]
        author = random.choice(author_candidates)

        comments.append({
            "ticket_key": ticket["key"],
            "comment_id": generate_id(),
            "author": author,
            "body": body,
            "created_at": format_datetime(comment_time),
        })

        comment_time = comment_time + timedelta(hours=random.randint(2, 48))

    return comments

def generate_tickets():
    """Generate all tickets (epics, stories, tasks, subtasks, bugs)."""
    tickets = []
    transitions = []
    comments = []

    ticket_counter = 13  # Start after epic keys

    print("  Generating Epics...")
    # 1. Generate Epics
    for epic in EPICS:
        tickets.append({
            "key": epic["key"],
            "summary": epic["name"],
            "description": epic["description"],
            "issue_type": "Epic",
            "status": "In Development",  # Epics are always in progress
            "priority": epic["priority"],
            "assignee": next(u["name"] for u in USERS if u["id"] == epic["owner"]),
            "reporter": "Sarah Chen",
            "component": epic["component"],
            "labels": ["epic", epic["component"].lower().replace(" ", "-")],
            "story_points": None,
            "sprint": None,
            "epic_link": None,
            "parent": None,
            "created_at": format_datetime(PROJECT_START_DATE),
            "updated_at": format_datetime(PROJECT_START_DATE + timedelta(days=random.randint(1, 30))),
            "resolved_at": None,
            "pr_link": None,
            "test_coverage": None,
            "docs_link": None,
            "code_reviewer": None,
            "uat_signoff": None,
        })

    # 2. Generate Stories per Epic
    print("  Generating Stories...")
    stories_per_epic = {}
    for epic in EPICS:
        component = epic["component"]
        templates = STORY_TEMPLATES.get(component, STORY_TEMPLATES["Infrastructure"])
        stories_per_epic[epic["key"]] = []

        # Generate 100-150 stories per epic
        num_stories = random.randint(100, 150)
        for _ in range(num_stories):
            ticket_counter += 1
            key = f"{PROJECT_KEY}-{ticket_counter}"
            template = random.choice(templates)

            # Fill in template variables
            summary = template[0].format(
                env=random.choice(["staging", "production", "DR"]),
                version=f"{random.randint(1, 5)}.{random.randint(0, 9)}",
                cloud=random.choice(["AWS", "GCP", "Azure"]),
                region=random.choice(["us-east-1", "us-west-2", "eu-west-1"]),
            )
            description = template[1]

            # Determine sprint and status
            sprint_num = random.randint(1, NUM_SPRINTS)
            created_date = random_date_in_sprint(max(1, sprint_num - random.randint(0, 2)))

            # 70% of tickets are production complete
            if random.random() < 0.70:
                status = "Production Complete"
                resolved_date = random_date_in_sprint(sprint_num)
                if resolved_date < created_date:
                    resolved_date = created_date + timedelta(days=random.randint(7, 21))
            else:
                status = choose_weighted(
                    list(STATUS_WEIGHTS_OPEN.keys()),
                    list(STATUS_WEIGHTS_OPEN.values())
                )
                resolved_date = None

            # Assign based on component
            role_map = {
                "Infrastructure": ["DevOps", "SRE", "Platform"],
                "Fraud Detection": ["ML", "Data Scientist"],
                "Credit Risk": ["ML", "Data Scientist"],
                "AML": ["Data Scientist", "Compliance"],
                "KYC": ["Backend", "ML"],
                "Data Platform": ["Data Engineer"],
                "Compliance": ["Compliance", "QA"],
                "MLOps": ["ML", "DevOps"],
                "Integrations": ["Backend"],
                "Security": ["Security"],
                "Analytics": ["Data Scientist", "Backend"],
                "Quality": ["QA"],
            }
            assignee = random_user_for_role(role_map.get(component, ["Backend"]))

            story_points = random.choice([1, 2, 3, 5, 8, 13])

            # For completed tickets, add completion metadata
            if status == "Production Complete":
                pr_link = f"https://github.com/finguard/platform/pull/{random.randint(100, 9999)}"
                test_coverage = f"{random.randint(75, 98)}%"
                docs_link = f"https://docs.finguard.ai/{component.lower().replace(' ', '-')}/{key}" if random.random() < 0.7 else None
                code_reviewer = random.choice([u["name"] for u in USERS if u["name"] != assignee["name"]])
                uat_signoff = random.choice(["Sarah Chen", "Rajesh Kumar"])
            else:
                pr_link = None
                test_coverage = None
                docs_link = None
                code_reviewer = None
                uat_signoff = None

            ticket = {
                "key": key,
                "summary": summary,
                "description": description,
                "issue_type": "Story",
                "status": status,
                "priority": choose_weighted(PRIORITIES, PRIORITY_WEIGHTS),
                "assignee": assignee["name"],
                "reporter": random.choice(["Sarah Chen", "Rajesh Kumar", "Michael Torres"]),
                "component": component,
                "labels": [component.lower().replace(" ", "-"), f"sprint-{sprint_num}"],
                "story_points": story_points,
                "sprint": f"Sprint {sprint_num}",
                "epic_link": epic["key"],
                "parent": None,
                "created_at": format_datetime(created_date),
                "updated_at": format_datetime(created_date + timedelta(hours=random.randint(24, 500))),
                "resolved_at": format_datetime(resolved_date) if resolved_date else None,
                "pr_link": pr_link,
                "test_coverage": test_coverage,
                "docs_link": docs_link,
                "code_reviewer": code_reviewer,
                "uat_signoff": uat_signoff,
            }
            tickets.append(ticket)
            stories_per_epic[epic["key"]].append(ticket)

            # Generate transitions
            ticket_transitions, _ = generate_full_workflow_transitions(ticket, created_date, status, assignee["name"])
            transitions.extend(ticket_transitions)

            # Generate comments
            ticket_comments = generate_comments_for_ticket(ticket, created_date, status)
            comments.extend(ticket_comments)

    # 3. Generate Tasks
    print(f"  Generating {TARGET_TASKS} tasks...")
    for i in range(TARGET_TASKS):
        ticket_counter += 1
        key = f"{PROJECT_KEY}-{ticket_counter}"

        epic = random.choice(EPICS)
        component = epic["component"]
        templates = STORY_TEMPLATES.get(component, STORY_TEMPLATES["Infrastructure"])
        template = random.choice(templates)

        summary = "Task: " + template[0].format(
            env=random.choice(["staging", "production", "DR"]),
            version=f"{random.randint(1, 5)}.{random.randint(0, 9)}",
            cloud=random.choice(["AWS", "GCP", "Azure"]),
            region=random.choice(["us-east-1", "us-west-2", "eu-west-1"]),
        )

        sprint_num = random.randint(1, NUM_SPRINTS)
        created_date = random_date_in_sprint(max(1, sprint_num - random.randint(0, 2)))

        if random.random() < 0.65:
            status = "Production Complete"
            resolved_date = random_date_in_sprint(sprint_num)
            if resolved_date < created_date:
                resolved_date = created_date + timedelta(days=random.randint(3, 14))
        else:
            status = choose_weighted(
                list(STATUS_WEIGHTS_OPEN.keys()),
                list(STATUS_WEIGHTS_OPEN.values())
            )
            resolved_date = None

        role_map = {
            "Infrastructure": ["DevOps", "SRE", "Platform"],
            "Fraud Detection": ["ML", "Data Scientist"],
            "Credit Risk": ["ML", "Data Scientist"],
            "AML": ["Data Scientist", "Compliance"],
            "KYC": ["Backend", "ML"],
            "Data Platform": ["Data Engineer"],
            "Compliance": ["Compliance", "QA"],
            "MLOps": ["ML", "DevOps"],
            "Integrations": ["Backend"],
            "Security": ["Security"],
            "Analytics": ["Data Scientist", "Backend"],
            "Quality": ["QA"],
        }
        assignee = random_user_for_role(role_map.get(component, ["Backend"]))

        ticket = {
            "key": key,
            "summary": summary,
            "description": template[1][:500] + "..." if len(template[1]) > 500 else template[1],
            "issue_type": "Task",
            "status": status,
            "priority": choose_weighted(PRIORITIES, PRIORITY_WEIGHTS),
            "assignee": assignee["name"],
            "reporter": assignee["name"],
            "component": component,
            "labels": [component.lower().replace(" ", "-"), "task"],
            "story_points": random.choice([1, 2, 3, 5]),
            "sprint": f"Sprint {sprint_num}",
            "epic_link": epic["key"],
            "parent": None,
            "created_at": format_datetime(created_date),
            "updated_at": format_datetime(created_date + timedelta(hours=random.randint(12, 200))),
            "resolved_at": format_datetime(resolved_date) if resolved_date else None,
            "pr_link": f"https://github.com/finguard/platform/pull/{random.randint(100, 9999)}" if status == "Production Complete" else None,
            "test_coverage": f"{random.randint(70, 95)}%" if status == "Production Complete" else None,
            "docs_link": None,
            "code_reviewer": random.choice([u["name"] for u in USERS]) if status == "Production Complete" else None,
            "uat_signoff": None,
        }
        tickets.append(ticket)

        # Generate simplified transitions for tasks
        ticket_transitions, _ = generate_full_workflow_transitions(ticket, created_date, status, assignee["name"])
        transitions.extend(ticket_transitions)

        if random.random() < 0.4:  # 40% of tasks have comments
            ticket_comments = generate_comments_for_ticket(ticket, created_date, status, min_comments=1, max_comments=3)
            comments.extend(ticket_comments)

    # 4. Generate Subtasks
    print(f"  Generating {TARGET_SUBTASKS} subtasks...")
    all_stories = [t for t in tickets if t["issue_type"] == "Story"]
    for i in range(TARGET_SUBTASKS):
        ticket_counter += 1
        key = f"{PROJECT_KEY}-{ticket_counter}"

        parent = random.choice(all_stories)
        component = parent["component"]

        subtask_template = random.choice(SUBTASK_TEMPLATES)
        summary = subtask_template.format(component=component)

        sprint_num = int(parent["sprint"].replace("Sprint ", ""))
        created_date = datetime.strptime(parent["created_at"], "%Y-%m-%dT%H:%M:%S.000+0000")
        created_date = created_date + timedelta(hours=random.randint(1, 48))

        # Subtasks follow parent status
        if parent["status"] == "Production Complete" and random.random() < 0.95:
            status = "Production Complete"
            resolved_date = created_date + timedelta(days=random.randint(1, 5))
        elif parent["status"] == "Production Complete":
            status = "Production Complete"
            resolved_date = created_date + timedelta(days=random.randint(1, 5))
        else:
            # Subtask in progress with parent
            status = random.choice(["In Development", "In Code Review", "In Testing", "Ready for Testing"])
            resolved_date = None

        ticket = {
            "key": key,
            "summary": summary,
            "description": f"Subtask of {parent['key']}: {summary}",
            "issue_type": "Sub-task",
            "status": status,
            "priority": parent["priority"],
            "assignee": parent["assignee"],
            "reporter": parent["assignee"],
            "component": component,
            "labels": ["subtask"],
            "story_points": random.choice([1, 2]),
            "sprint": parent["sprint"],
            "epic_link": parent["epic_link"],
            "parent": parent["key"],
            "created_at": format_datetime(created_date),
            "updated_at": format_datetime(created_date + timedelta(hours=random.randint(4, 72))),
            "resolved_at": format_datetime(resolved_date) if resolved_date else None,
            "pr_link": None,
            "test_coverage": None,
            "docs_link": None,
            "code_reviewer": None,
            "uat_signoff": None,
        }
        tickets.append(ticket)

        # Simplified transitions for subtasks
        if status == "Production Complete":
            transitions.append({
                "ticket_key": key,
                "from_status": "Open",
                "to_status": "In Development",
                "changed_by": ticket["assignee"],
                "changed_at": format_datetime(created_date + timedelta(hours=1)),
            })
            transitions.append({
                "ticket_key": key,
                "from_status": "In Development",
                "to_status": "Production Complete",
                "changed_by": ticket["assignee"],
                "changed_at": format_datetime(resolved_date),
            })

    # 5. Generate Bugs
    print(f"  Generating {TARGET_BUGS} bugs...")
    for i in range(TARGET_BUGS):
        ticket_counter += 1
        key = f"{PROJECT_KEY}-{ticket_counter}"

        bug_template = random.choice(BUG_TEMPLATES)
        summary = bug_template[0]
        priority = bug_template[1]
        component = bug_template[2]
        bug_description = bug_template[3]

        sprint_num = random.randint(3, NUM_SPRINTS)
        created_date = random_date_in_sprint(sprint_num)

        # 75% of bugs are resolved
        if random.random() < 0.75:
            status = "Production Complete"
            resolved_date = created_date + timedelta(days=random.randint(1, 14))
        else:
            status = choose_weighted(
                list(STATUS_WEIGHTS_OPEN.keys()),
                list(STATUS_WEIGHTS_OPEN.values())
            )
            resolved_date = None

        role_map = {
            "Infrastructure": ["DevOps", "SRE", "Platform"],
            "Fraud Detection": ["ML", "Data Scientist"],
            "Credit Risk": ["ML", "Data Scientist"],
            "AML": ["Data Scientist", "Compliance"],
            "KYC": ["Backend", "ML"],
            "Data Platform": ["Data Engineer"],
            "Compliance": ["Compliance", "QA"],
            "MLOps": ["ML", "DevOps"],
            "Integrations": ["Backend"],
            "Security": ["Security"],
            "Analytics": ["Data Scientist", "Backend"],
            "Quality": ["QA"],
        }
        assignee = random_user_for_role(role_map.get(component, ["Backend"]))
        reporter = random_user_for_role(["QA", "PM", "Backend"])

        epic_key = next((e["key"] for e in EPICS if e["component"] == component), EPICS[0]["key"])

        full_description = f"""**Bug Summary:**
{bug_description}

**Steps to Reproduce:**
1. Navigate to the affected feature
2. Perform the triggering action
3. Observe the error behavior

**Expected Behavior:**
System should process correctly without errors.

**Actual Behavior:**
{summary}

**Environment:**
- Environment: {random.choice(["Production", "Staging", "UAT"])}
- Version: {random.randint(1, 3)}.{random.randint(0, 9)}.{random.randint(0, 99)}
- Browser/Client: N/A (Backend)

**Impact:**
- Severity: {priority}
- Affected Users: {random.choice(["All users", "10% of users", "Specific segment"])}
- Business Impact: {random.choice(["High - Revenue affecting", "Medium - User experience", "Low - Edge case"])}

**Logs/Screenshots:**
[Attached in comments]
"""

        ticket = {
            "key": key,
            "summary": f"BUG: {summary}",
            "description": full_description,
            "issue_type": "Bug",
            "status": status,
            "priority": priority,
            "assignee": assignee["name"],
            "reporter": reporter["name"],
            "component": component,
            "labels": ["bug", component.lower().replace(" ", "-"), f"severity-{priority.lower()}"],
            "story_points": random.choice([1, 2, 3, 5]),
            "sprint": f"Sprint {sprint_num}",
            "epic_link": epic_key,
            "parent": None,
            "created_at": format_datetime(created_date),
            "updated_at": format_datetime(created_date + timedelta(hours=random.randint(12, 168))),
            "resolved_at": format_datetime(resolved_date) if resolved_date else None,
            "pr_link": f"https://github.com/finguard/platform/pull/{random.randint(100, 9999)}" if status == "Production Complete" else None,
            "test_coverage": None,
            "docs_link": None,
            "code_reviewer": random.choice([u["name"] for u in USERS]) if status == "Production Complete" else None,
            "uat_signoff": None,
        }
        tickets.append(ticket)

        # Generate transitions for bugs (simplified workflow)
        ticket_transitions, _ = generate_full_workflow_transitions(ticket, created_date, status, assignee["name"])
        transitions.extend(ticket_transitions)

        # Bugs have more comments (investigation, RCA)
        ticket_comments = generate_comments_for_ticket(ticket, created_date, status, min_comments=2, max_comments=8)
        comments.extend(ticket_comments)

    return tickets, transitions, comments

# ============================================================================
# MAIN EXECUTION
# ============================================================================

def main():
    print("=" * 70)
    print("FinGuard AI Dataset Generator")
    print("Intelligent Fraud Detection & Risk Management Platform")
    print("=" * 70)
    print(f"Project: {PROJECT_NAME}")
    print(f"Output directory: {OUTPUT_DIR}")
    print()
    print("Workflow: Open → Requirement Analysis → Requirement Review →")
    print("          Ready for Development → In Development → In Code Review →")
    print("          Ready for Testing → In Testing → Ready for UAT →")
    print("          In UAT → Pre-Production → Production Complete")
    print()

    # Generate sprints
    print("Generating sprints...")
    sprints = generate_sprints()
    print(f"  Created {len(sprints)} sprints")

    # Generate all tickets
    print("\nGenerating tickets...")
    print(f"  Target: {TARGET_EPICS} epics, ~{TARGET_STORIES} stories, {TARGET_TASKS} tasks, {TARGET_SUBTASKS} subtasks, {TARGET_BUGS} bugs")
    tickets, transitions, comments = generate_tickets()

    # Summary statistics
    issue_type_counts = {}
    for t in tickets:
        issue_type_counts[t["issue_type"]] = issue_type_counts.get(t["issue_type"], 0) + 1

    print(f"\nGenerated:")
    for itype, count in sorted(issue_type_counts.items()):
        print(f"  {itype}: {count}")
    print(f"  Total tickets: {len(tickets)}")
    print(f"  Total transitions: {len(transitions)}")
    print(f"  Total comments: {len(comments)}")

    # Save to CSV files
    print("\nSaving CSV files...")

    # 1. Users
    users_file = OUTPUT_DIR / "finguard_users.csv"
    user_fieldnames = ["id", "name", "email", "role", "department", "seniority", "role_type"]
    with open(users_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=user_fieldnames)
        writer.writeheader()
        for user in USERS:
            writer.writerow({k: user.get(k, "") for k in user_fieldnames})
    print(f"  Saved: {users_file}")

    # 2. Sprints
    sprints_file = OUTPUT_DIR / "finguard_sprints.csv"
    with open(sprints_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=sprints[0].keys())
        writer.writeheader()
        writer.writerows(sprints)
    print(f"  Saved: {sprints_file}")

    # 3. Tickets
    tickets_file = OUTPUT_DIR / "finguard_tickets.csv"
    fieldnames = [
        "key", "summary", "description", "issue_type", "status", "priority",
        "assignee", "reporter", "component", "labels", "story_points", "sprint",
        "epic_link", "parent", "created_at", "updated_at", "resolved_at",
        "pr_link", "test_coverage", "docs_link", "code_reviewer", "uat_signoff"
    ]
    with open(tickets_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for ticket in tickets:
            row = ticket.copy()
            row["labels"] = ",".join(row["labels"]) if row["labels"] else ""
            writer.writerow(row)
    print(f"  Saved: {tickets_file}")

    # 4. Transitions
    transitions_file = OUTPUT_DIR / "finguard_transitions.csv"
    with open(transitions_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=["ticket_key", "from_status", "to_status", "changed_by", "changed_at"])
        writer.writeheader()
        writer.writerows(transitions)
    print(f"  Saved: {transitions_file}")

    # 5. Comments
    comments_file = OUTPUT_DIR / "finguard_comments.csv"
    with open(comments_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=["ticket_key", "comment_id", "author", "body", "created_at"])
        writer.writeheader()
        writer.writerows(comments)
    print(f"  Saved: {comments_file}")

    # 6. Jira import format (first 5000 for bulk import limit)
    jira_import_file = OUTPUT_DIR / "finguard_jira_import.csv"
    jira_fieldnames = [
        "Summary", "Issue Type", "Status", "Priority", "Assignee", "Reporter",
        "Description", "Labels", "Story Points", "Sprint", "Epic Link", "Parent"
    ]
    with open(jira_import_file, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=jira_fieldnames)
        writer.writeheader()
        for ticket in tickets[:5000]:
            writer.writerow({
                "Summary": ticket["summary"],
                "Issue Type": ticket["issue_type"],
                "Status": ticket["status"],
                "Priority": ticket["priority"],
                "Assignee": ticket["assignee"],
                "Reporter": ticket["reporter"],
                "Description": ticket["description"][:5000] if ticket["description"] else "",  # Truncate for import
                "Labels": ",".join(ticket["labels"]) if ticket["labels"] else "",
                "Story Points": ticket["story_points"],
                "Sprint": ticket["sprint"],
                "Epic Link": ticket["epic_link"],
                "Parent": ticket["parent"],
            })
    print(f"  Saved: {jira_import_file} (first 5000 tickets)")

    # Statistics summary
    print("\n" + "=" * 70)
    print("DATASET STATISTICS")
    print("=" * 70)

    status_counts = {}
    for t in tickets:
        status_counts[t["status"]] = status_counts.get(t["status"], 0) + 1

    print("\nTickets by Status:")
    for status in STATUSES + ["Blocked", "On Hold", "Cancelled"]:
        count = status_counts.get(status, 0)
        if count > 0:
            print(f"  {status}: {count} ({100*count/len(tickets):.1f}%)")

    component_counts = {}
    for t in tickets:
        component_counts[t["component"]] = component_counts.get(t["component"], 0) + 1

    print("\nTickets by Component:")
    for component, count in sorted(component_counts.items(), key=lambda x: -x[1]):
        print(f"  {component}: {count}")

    done_tickets = [t for t in tickets if t["status"] == "Production Complete"]
    with_pr = len([t for t in done_tickets if t["pr_link"]])
    with_reviewer = len([t for t in done_tickets if t["code_reviewer"]])
    with_coverage = len([t for t in done_tickets if t["test_coverage"]])
    with_docs = len([t for t in done_tickets if t["docs_link"]])

    print(f"\nClosed Ticket Completeness ({len(done_tickets)} tickets):")
    print(f"  With PR Link: {with_pr} ({100*with_pr/len(done_tickets):.1f}%)")
    print(f"  With Code Reviewer: {with_reviewer} ({100*with_reviewer/len(done_tickets):.1f}%)")
    print(f"  With Test Coverage: {with_coverage} ({100*with_coverage/len(done_tickets):.1f}%)")
    print(f"  With Docs Link: {with_docs} ({100*with_docs/len(done_tickets):.1f}%)")

    print("\n" + "=" * 70)
    print("GENERATION COMPLETE")
    print("=" * 70)
    print(f"\nFiles created in: {OUTPUT_DIR}")
    print("\nNext steps:")
    print("1. Review generated CSV files")
    print("2. Import finguard_jira_import.csv into Jira")
    print("3. Use finguard_tickets.csv for research analysis")
    print("4. Publish to Zenodo/Hugging Face with documentation")

if __name__ == "__main__":
    main()
