h1. Functional Test Case Document

----

h2. Document Header

|| Field || Value ||
| Feature Name | {{SUMMARY}} |
| JIRA Issue | {{ISSUE_KEY}} |
| Test Suite ID | FT-{{ISSUE_KEY}}-001 |
| Date | {{DATE}} |
| Author | AI-Generated (Developer Insight Engine) |
| Tester | {{ASSIGNEE}} |
| Reviewer | {{REPORTER}} |
| Priority | {{PRIORITY}} |
| Components | {{COMPONENTS}} |
| Labels | {{LABELS}} |
| Status | Draft |

----

h2. 1. Test Objective

This document describes end-to-end functional tests for the feature described in JIRA ticket {{ISSUE_KEY}}: _{{SUMMARY}}_.

The goal is to validate that the feature behaves correctly from a user/system perspective across all defined scenarios, including:
* Primary user flows (happy path)
* Alternate flows and optional branches
* Negative / error scenarios
* Integration with dependent systems ({{COMPONENTS}})

----

h2. 2. Test Environment

|| Property || Value ||
| System Under Test | {{SUT_NAME}} |
| Environment | {{TEST_ENV}} (staging / QA / local) |
| Base URL | {{BASE_URL}} |
| API Tool | curl / Postman / pytest-requests |
| Test Data Source | {{TEST_DATA_SOURCE}} |
| Browser (if UI) | {{BROWSER}} |
| Authentication | {{AUTH_METHOD}} |
| JIRA Components | {{COMPONENTS}} |

h3. 2.1 Service Endpoints Under Test

|| Endpoint || Method || Description ||
| {{ENDPOINT_1}} | {{HTTP_METHOD_1}} | {{ENDPOINT_1_DESC}} |
| {{ENDPOINT_2}} | {{HTTP_METHOD_2}} | {{ENDPOINT_2_DESC}} |
| {{ENDPOINT_3}} | {{HTTP_METHOD_3}} | {{ENDPOINT_3_DESC}} |

----

h2. 3. Preconditions

The following conditions must be satisfied before executing any test scenario:

* {{PRECONDITION_1}}
* {{PRECONDITION_2}}
* {{PRECONDITION_3}}
* Historical data ingested: relevant tickets indexed in knowledge base
* Server running and health check passing: {code}curl http://localhost:8000/health{code}
* Environment variables configured: JIRA credentials, GROQ_API_KEY

----

h2. 4. Test Scenarios

h3. 4.1 Scenario Summary

|| Scenario ID || Description || Type || Priority || Status ||
| TS-001 | {{TS_001_TITLE}} | Happy Path | {{PRIORITY}} | Not Run |
| TS-002 | {{TS_002_TITLE}} | Alternate Flow | Medium | Not Run |
| TS-003 | {{TS_003_TITLE}} | Negative | High | Not Run |
| TS-004 | {{TS_004_TITLE}} | Integration | {{PRIORITY}} | Not Run |
| TS-005 | {{TS_005_TITLE}} | Edge Case | Low | Not Run |
| {{TS_NNN}} | {{TS_NNN_TITLE}} | {{TS_NNN_TYPE}} | {{PRIORITY}} | Not Run |

----

h3. 4.2 Detailed Test Scenarios

h4. TS-001: {{TS_001_TITLE}}

*Type:* Happy Path
*Priority:* {{PRIORITY}}
*Feature Area:* {{COMPONENTS}}

*Description:* {{TS_001_DESCRIPTION}}

*Test Data:*
{code:json}
{{TS_001_TEST_DATA}}
{code}

*Steps:*
# {{TS_001_STEP_1}}
# {{TS_001_STEP_2}}
# {{TS_001_STEP_3}}
# {{TS_001_STEP_4}}
# Verify response matches expected output

*Expected Result:* {{TS_001_EXPECTED}}

*Actual Result:* _(populate during execution)_

*Status:* Not Run

*Notes:* {{TS_001_NOTES}}

----

h4. TS-002: {{TS_002_TITLE}}

*Type:* Alternate Flow
*Priority:* Medium

*Description:* {{TS_002_DESCRIPTION}}

*Test Data:*
{code:json}
{{TS_002_TEST_DATA}}
{code}

*Steps:*
# {{TS_002_STEP_1}}
# {{TS_002_STEP_2}}
# {{TS_002_STEP_3}}

*Expected Result:* {{TS_002_EXPECTED}}

*Actual Result:* _(populate during execution)_

*Status:* Not Run

----

h4. TS-003: {{TS_003_TITLE}} (Negative Scenario)

*Type:* Negative
*Priority:* High

*Description:* {{TS_003_DESCRIPTION}}

*Test Data:* {{TS_003_TEST_DATA}}

*Steps:*
# {{TS_003_STEP_1}}
# {{TS_003_STEP_2}}
# Verify system returns appropriate error response

*Expected Result:* HTTP {{TS_003_EXPECTED_STATUS}} with error message: {{TS_003_EXPECTED_ERROR}}

*Actual Result:* _(populate during execution)_

*Status:* Not Run

----

h4. TS-004: {{TS_004_TITLE}} (Integration Scenario)

*Type:* Integration
*Priority:* {{PRIORITY}}
*Integrates With:* {{DEP_TICKET_1}}, {{COMPONENTS}}

*Description:* {{TS_004_DESCRIPTION}}

*Steps:*
# {{TS_004_STEP_1}}
# {{TS_004_STEP_2}}
# {{TS_004_STEP_3}}
# Verify downstream system state is updated correctly

*Expected Result:* {{TS_004_EXPECTED}}

*Actual Result:* _(populate during execution)_

*Status:* Not Run

----

h2. 5. Regression Checklist

_Verify the following existing features are NOT broken by the changes introduced for {{ISSUE_KEY}}:_

|| Feature || Endpoint / Path || Verified By || Status ||
| Gap Analysis Webhook | POST /webhook/jira | {{ASSIGNEE}} | Not Run |
| Feedback Submission | POST /feedback/gap | {{ASSIGNEE}} | Not Run |
| JiraMatch Search | POST /jira-match/search | {{ASSIGNEE}} | Not Run |
| Health Check | GET /health | {{ASSIGNEE}} | Not Run |
| Feedback Stats | GET /feedback/stats | {{ASSIGNEE}} | Not Run |
| {{REGRESSION_FEATURE_1}} | {{REGRESSION_ENDPOINT_1}} | {{ASSIGNEE}} | Not Run |

----

h2. 6. Test Execution Summary

|| Metric || Count ||
| Total Scenarios | {{TOTAL_SCENARIOS}} |
| Passed | 0 |
| Failed | 0 |
| Blocked | 0 |
| Not Run | {{TOTAL_SCENARIOS}} |

h3. Defects Raised

|| Defect ID | Scenario ID | Description | Severity | JIRA Key | Status ||
| DEF-001 | {{TS_REF}} | {{DEFECT_DESCRIPTION}} | {{SEVERITY}} | {{DEFECT_JIRA_KEY}} | Open |

_No defects found — populate this table during test execution._

----

h2. 7. Sign-off

|| Role || Name || Date || Signature ||
| Tester | {{ASSIGNEE}} | {{DATE}} | |
| Reviewer | {{REPORTER}} | {{DATE}} | |
| QA Lead | {{QA_LEAD}} | {{DATE}} | |

*Sign-off Criteria:*
* All High and {{PRIORITY}} scenarios passed
* No open Critical or High severity defects
* Regression checklist fully verified
* Coverage ≥ 80% of defined scenarios

----

h2. 8. Revision History

|| Version || Date || Author || Change Description ||
| 1.0 | {{DATE}} | Developer Insight Engine (AI) | Initial functional test document generated from JIRA ticket {{ISSUE_KEY}} |

----

{info}
*Auto-generated by Developer Insight Engine*
Source ticket: [{{ISSUE_KEY}}|{{JIRA_INSTANCE}}/browse/{{ISSUE_KEY}}]
Feature: {{SUMMARY}}
Generated on: {{DATE}}
Model: Llama 3.3 70B via Groq API
{info}
