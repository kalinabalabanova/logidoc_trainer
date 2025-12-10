---
description: Creates a specification for a system element
auto_execution_mode: 1
---

**Parameters**: 
- `{ELEMENT_NAME}` - The name of the system element to create specification for (e.g., "Files API", "Upload Widget")

## 1. Gather System Element Information
- Ask the user to clarify the element type: Service, App, Component, or Library
- Ask about the element's primary purpose and functionality
- Identify the target users or consumers of this system element
- Ask about any specific requirements or constraints

## 2. Review Aurora Blueprints Context
- Read `.aurora/blueprints/project-brief.md` to understand project context and goals
- Read `.aurora/blueprints/project-business-objects.md` to understand relevant business entities
- Read `.aurora/blueprints/system-elements.md` to understand existing system architecture
- Read `.aurora/blueprints/technology-stack.md` for approved technologies
- Check `.aurora/blueprints/docs-pool/` for any additional relevant documentation

## 3. Analyze Dependencies and Integration Points
- Identify which existing system elements {ELEMENT_NAME} will interact with
- Determine required APIs, databases, or external services
- Consider authentication and authorization requirements
- Identify data flow and communication patterns

## 4. Create Specification Document
Create a comprehensive specification in `/{element-type}/{element-name}/docs/{element-name}-spec.md` where:
- `{element-type}` is the appropriate directory (backend, frontend, frontend-components, backend-components, frontend-lib, backend-lib)
- `{element-name}` is {ELEMENT_NAME} converted to lowercase, spaces to dashes
- Create the docs folder if it doesn't exist

The specification should include the following sections:

### Required Specification Sections:
- **Overview**: Purpose, scope, and high-level description
- **Functional Requirements**: What the system element must do
- **Technical Requirements**: Performance, scalability, security requirements
- **Technology Stack**: Specific technologies from approved stack
- **Architecture**: High-level design and system element structure
- **API Contracts**: Endpoints, request/response formats (if applicable)
- **Data Models**: Database schemas, data structures
- **Integration Points**: How it connects with other system elements
- **Security Considerations**: Authentication, authorization, data protection
- **Error Handling**: Error scenarios and responses
- **Testing Strategy**: Unit, integration, and acceptance testing approach
- **Deployment**: Deployment requirements and configuration

## 5. Validate Specification
- Ensure all sections are complete and detailed
- Verify technology choices align with `.aurora/blueprints/technology-stack.md`
- Check that integration points match existing system elements
- Confirm business object usage aligns with `.aurora/blueprints/project-business-objects.md`
- Ask the user to review and approve the specification

## 6. Update Documentation
- Add reference to the new specification in relevant blueprint documents
- Update `.aurora/blueprints/system-elements.md` if this is a new element
- Link the specification to any related existing documentation  