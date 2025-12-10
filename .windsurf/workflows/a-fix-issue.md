---
description: Fix a bug or a business logic issue in a system element.
auto_execution_mode: 1
---

**Parameters**: 
- `{ELEMENT_NAME}` - The name of the system element where the issue occurs (e.g., "Files API", "Upload Widget")
- `{ISSUE_DESCRIPTION}` - Description of the issue, error snippet, exception, or visible error behavior

## 1. Locate System Element and Issue Context
- Determine the affected elements (Service, App, Component, Library) and locate theirs directories
- Find specifications in `/{element-type}/{element-name}/docs/{element-name}-spec.md`
- Find development plan in `/{element-type}/{element-name}/docs/{element-name}-dev-plan.md`
- Examine the codebase in the element's directory

## 2. Analyze Issue Details
- Parse {ISSUE_DESCRIPTION} to understand the problem:
  - If error snippet/exception: Extract error type, stack trace, and error message
  - If behavioral description: Identify expected vs. actual behavior
  - If visual error: Understand UI/UX impact and user experience issues
- Identify the specific files, functions, or components involved

## 3. Root Cause Investigation
- Inspect the cause thoroughly - look at the project overall, do not assume quickly
- Review related code, configuration files, and dependencies
- Check integration points with other system elements
- Examine data flow and API contracts if applicable
- Consider recent changes that might have introduced the issue

## 4. Review Aurora Guidelines for Context
- Read `.aurora/blueprints/project-brief.md` to understand project context and goals
- Read `.aurora/blueprints/project-business-objects.md` to understand business entities
- Read `.aurora/blueprints/system-elements.md` to understand system architecture
- Read `.aurora/backend-coding-guide.md` for backend issues
- Read `.aurora/frontend-coding-guide.md` for frontend issues
- Check `.aurora/blueprints/technology-stack.md` for approved patterns

## 5. Implement Fix
- Apply the minimal necessary fix to resolve the issue
- Follow Aurora coding guidelines and established patterns
- Ensure the fix doesn't break other functionality
- Do not add unnecessary debug info lines unless specifically requested
- Test the fix to verify it resolves the issue

## 6. Validate Fix
- Verify the issue is completely resolved
- Test related functionality to ensure no regressions
- Check integration points with other system elements
- Confirm the fix aligns with system architecture principles

## 7. Update Documentation to Prevent Recurrence
- Review the specification and development plan for {ELEMENT_NAME}
- Identify which requirements could be added/modified to prevent this issue
- Update requirements in specification (not solutions or problems)
- Update development plan tasks if needed to include preventive measures
- Do not document the specific problem or solution - focus on improved requirements
- Do not add additional standalone documents

## 8. Report Resolution
- Explain the root cause of the issue
- Describe the fix implemented
- Document any specification or development plan updates made
- Highlight preventive measures added to avoid similar issues