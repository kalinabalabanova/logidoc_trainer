---
description: Develops a feature and adds it to the corresponding system element spec and development plan. The feature might be missing completely or halfway done.
auto_execution_mode: 1
---

**Parameters**: 
- `{ELEMENT_NAME}` - The name of the system element containing the feature (e.g., "Files API", "Upload Widget")
- `{FEATURE_NAME}` - The name of the feature to develop (e.g., "File Upload", "User Authentication")

## 1. Locate System Element Documentation
- Determine element type (Service, App, Component, Library) and locate its directory
- Find specification in `/{element-type}/{element-name}/docs/{element-name}-spec.md`
- Find development plan in `/{element-type}/{element-name}/docs/{element-name}-dev-plan.md`
- If either document doesn't exist, ask user to create them first using appropriate workflows

## 2. Analyze Feature Requirements
- Review the specification to see if {FEATURE_NAME} is described
- Check the development plan for related tasks and implementation details
- Examine the current codebase to evaluate feature completion status
- Identify what functionality is missing or incomplete

## 3. Review Aurora Guidelines
- Read `.aurora/blueprints/project-brief.md` to understand project context and goals
- Read `.aurora/blueprints/project-business-objects.md` to understand business entities
- Read `.aurora/blueprints/technology-stack.md` for approved technologies
- Read `.aurora/backend-coding-guide.md` for backend features
- Read `.aurora/frontend-coding-guide.md` for frontend features
- Check `.aurora/blueprints/system-elements.md` for integration requirements

## 4. Update Documentation (if needed)
If {FEATURE_NAME} is missing or significantly different from current implementation:
- Ask user whether to update specification and development plan
- Add missing feature requirements to specification
- Add corresponding implementation tasks to development plan


## 5. Implement Feature
- Follow the development plan tasks for {FEATURE_NAME}
- Implement missing functionality according to specification requirements
- Ensure compliance with Aurora coding guidelines
- Add proper error handling and logging
- Include necessary tests if applicable

## 6. Validate Implementation
- Verify feature works according to specification requirements
- Test integration points with other system elements
- Ensure code follows established patterns and conventions
- Check that all development plan tasks for this feature are implemented

## 7. Update System Documentation
- Document any new API endpoints or interfaces in the specification
- Update integration points if the feature affects other system elements
- Add any new dependencies or configuration requirements
- Mark the development plan item(s) as done