---
description: Develops a new system element according to the aurora blueprints.
auto_execution_mode: 1
---

**Parameters**: 
- `{ELEMENT_NAME}` - The name of the system element to develop (e.g., "Files API", "Upload Widget")

## 1. Validate Element Requirements
- Check if {ELEMENT_NAME} exists in `.aurora/blueprints/system-elements.md`
- If it doesn't exist, ask the user:
  - What type of element is this? (Service, App, Component, Library)
  - What is the purpose and main functionality?
  - What other elements does it depend on?
  - Should it be added to the system elements list?

## 2. Determine Element Type and Location
Based on the element type, determine the correct directory structure for {ELEMENT_NAME}:
- **Service**: `/backend/{element-name}/` (convert {ELEMENT_NAME} to lowercase, spaces to dashes)
- **App**: `/frontend/{element-name}/` (convert {ELEMENT_NAME} to lowercase, spaces to dashes)  
- **Component**: `/frontend-components/` or `/backend-components/`
- **Library**: `/frontend-lib/` or `/backend-lib/`

## 3. Review Aurora Blueprints and Guidelines
- Read `.aurora/blueprints/project-brief.md` to understand project context and goals
- Read `.aurora/blueprints/project-business-objects.md` to understand business entities
- Read `.aurora/blueprints/technology-stack.md` for approved technologies
- Read `.aurora/backend-coding-guide.md` for backend elements
- Read `.aurora/frontend-coding-guide.md` for frontend elements
- Ensure compliance with established patterns and conventions

## 4. Check Dependencies and Integration Points
- Review existing system elements that this new element will interact with
- Identify required APIs, databases, or external services
- Check for potential naming conflicts or duplications

## 5. Create Element Specification
If the element is complex, check if a specification exists in `/{element-type}/{element-name}/docs/{element-name}-spec.md`. If not, use `/a-create-spec` workflow to create a detailed specification first, including:
- Purpose and scope
- Technical requirements
- API contracts (if applicable)
- Data models
- Integration points

## 6. Create Development Plan
After checking the specification, check if there is a development plan in `/{element-type}/{element-name}/docs/{element-name}-dev-plan.md`. If not use `/a-create-dev-plan` workflow to create a detailed development plan that breaks down the implementation into manageable tasks and phases. 

## 7. Implement the Element
- Create the directory structure according to element type, including `docs/` folder
- Implement core functionality following coding guidelines
- Add necessary configuration files (package.json, requirements.txt, etc.)
- Include proper error handling and logging
- Add basic tests if applicable
- For each item, mark corresponding plan item as done.

## 8. Update System Documentation
- Add {ELEMENT_NAME} to `.aurora/blueprints/system-elements.md`
- Update any relevant architectural documentation
- Document API endpoints or interfaces if applicable

## 9. Validate Implementation
- Ensure the element follows naming conventions
- Verify it's in the correct directory structure
- Check that all dependencies are properly declared
- Test basic functionality if possible