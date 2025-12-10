---
description: Creates the spec and dev plan for an existing system element which lacks Aurora principles
auto_execution_mode: 1
---

**Parameters**: 
- `{ELEMENT_NAME}` - The name of the existing system element to document (e.g., "Files API", "Upload Widget")

## 1. Locate and Analyze Existing Element
- Determine element type (Service, App, Component, Library) by examining the codebase
- Find the element's directory structure and current implementation
- Identify the element's main functionality, dependencies, and integration points
- Check if documentation already exists in `/{element-type}/{element-name}/docs/`

## 2. Review Aurora Blueprints Context
- Read `.aurora/blueprints/project-brief.md` to understand project context and goals
- Read `.aurora/blueprints/project-business-objects.md` to understand business entities
- Read `.aurora/blueprints/system-elements.md` to see if element is listed
- Read `.aurora/blueprints/technology-stack.md` for approved technologies
- Check `.aurora/blueprints/docs-pool/` for any additional relevant documentation

## 3. Analyze Current Implementation
- Examine the codebase to understand:
  - Current functionality and features
  - API endpoints and contracts (if applicable)
  - Data models and database schemas
  - Integration points with other system elements
  - Technology stack used
  - Configuration and deployment setup

## 4. Check Existing Documentation
- Look for existing specification in `/{element-type}/{element-name}/docs/{element-name}-spec.md`
- Look for existing development plan in `/{element-type}/{element-name}/docs/{element-name}-dev-plan.md`
- If documentation exists, ask user whether to:
  - Update existing documentation to Aurora standards
  - Recreate documentation from scratch
  - Skip documentation creation

## 5. Create Aurora-Compliant Specification
Use `/a-create-spec` workflow approach to create `/{element-type}/{element-name}/docs/{element-name}-spec.md` with:

### Required Specification Sections:
- **Overview**: Purpose, scope, and high-level description based on current implementation
- **Functional Requirements**: What the system element currently does and should do
- **Technical Requirements**: Performance, scalability, security requirements
- **Technology Stack**: Current technologies used (validate against approved stack)
- **Architecture**: Current design and system element structure
- **API Contracts**: Existing endpoints, request/response formats (if applicable)
- **Data Models**: Current database schemas, data structures
- **Integration Points**: How it currently connects with other system elements
- **Security Considerations**: Current authentication, authorization, data protection
- **Error Handling**: Current error scenarios and responses
- **Testing Strategy**: Current and recommended testing approach
- **Deployment**: Current deployment setup and configuration

## 6. Create Aurora-Compliant Development Plan
Use `/a-create-dev-plan` workflow approach to create `/{element-type}/{element-name}/docs/{element-name}-dev-plan.md` with:

### Required Development Plan Sections:
- **Overview**: Summary of current implementation and future improvements
- **Current State Assessment**: What's already implemented vs. what's missing
- **Aurora Compliance Tasks**: Tasks to bring element up to Aurora standards
- **Implementation Phases**: Logical groupings of improvement tasks
- **Detailed Task List**: Step-by-step tasks to improve the element
- **Integration Points**: Current and improved API calls, data exchanges
- **Testing Strategy**: Unit tests, integration tests, acceptance criteria
- **Deployment Notes**: Current and improved deployment configuration

## 7. Identify Aurora Compliance Gaps
- Compare current implementation against Aurora coding guidelines
- Identify technology stack compliance issues
- Note missing error handling, logging, or testing
- Document integration inconsistencies with other system elements
- Highlight security or performance concerns

## 8. Update System Documentation
- Add {ELEMENT_NAME} to `.aurora/blueprints/system-elements.md` if not already listed
- Update system architecture documentation to reflect current state
- Document any discovered integration points or dependencies
- Link the new specification and development plan to relevant blueprint documents

## 9. Recommend Improvement Actions
- Prioritize Aurora compliance tasks based on:
  - Security and stability impact
  - Integration requirements with other elements
  - Technology stack alignment
  - Code quality and maintainability
- Suggest which tasks should be addressed first
- Identify any breaking changes that might affect other system elements