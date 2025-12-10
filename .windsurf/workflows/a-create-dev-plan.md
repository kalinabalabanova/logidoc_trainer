---
description: Creates a detailed development plan for a system element specification
auto_execution_mode: 1
---

**Parameters**: 
- `{ELEMENT_NAME}` - The name of the system element to create development plan for (e.g., "Files API", "Upload Widget")

## 1. Locate and Review Specification
- Find the specification in `/{element-type}/{element-name}/docs/{element-name}-spec.md`
- If specification doesn't exist, ask user to create it first using `/a-create-spec`
- Review all sections of the specification thoroughly

## 2. Review Project Context
- Read `.aurora/blueprints/project-brief.md` to understand project context and goals
- Read `.aurora/blueprints/project-business-objects.md` to understand business entities
- Read `.aurora/blueprints/system-elements.md` for existing system architecture
- Read `.aurora/backend-coding-guide.md` for backend elements
- Read `.aurora/frontend-coding-guide.md` for frontend elements
- Read `.aurora/blueprints/technology-stack.md` for approved technologies

## 3. Analyze Integration Requirements
- For frontend elements: Check what backend endpoints are needed
- For backend elements: Identify database schemas and external API integrations
- Ensure consistent object matching between frontend and backend
- Review authentication and authorization requirements

## 4. Create Development Plan Document
Create a detailed development plan in `/{element-type}/{element-name}/docs/{element-name}-dev-plan.md` with:

### Required Development Plan Sections:
- **Overview**: Summary of what will be implemented
- **Prerequisites**: Dependencies that must be completed first
- **Implementation Phases**: Logical groupings of related tasks
- **Detailed Task List**: Step-by-step implementation tasks in correct order
- **Integration Points**: Specific API calls, data exchanges, authentication flows
- **Testing Strategy**: Unit tests, integration tests, acceptance criteria
- **Deployment Notes**: Configuration, environment setup, deployment steps

## 5. Structure Task List
- Order tasks by dependencies (prerequisites first)
- Group related functionality together
- Include specific technical details for each task
- Reference relevant coding guidelines and patterns
- Do not include time estimates
- Make tasks actionable and specific enough to follow when coding

## 6. Validate Development Plan
- Ensure all specification requirements are covered
- Verify task order makes logical sense
- Check that integration points are clearly defined
- Confirm alignment with project coding standards

