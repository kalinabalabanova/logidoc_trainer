# Frontend Coding Guide

- App frontends must be placed in /frontend. Each app should be placed in a separate folder named after the app itself, lower case spaces converted to dashes.
- Components must be places in /frontend-components folder.
- Use best practices when structuring frontend project files and folders
- Read the most recent documentation from the internet when  implementing frontend features.
- keep the app UX consistent across the different modules following the same layouts for typical screens. For example list screens should have the same layout, details screens should have the same layout, create screens should have the same layout, edit screens should have the same layout.
- Create and edit screens must use left-aligned layout with `space-y-6` container, `grid gap-6 md:grid-cols-2` for form cards, and `CardContent` with `pt-6` class without secondary card titles.
- All data tables must have consistent styling with proper borders, rounded corners, and white backgrounds using `border rounded-lg bg-white` or `rounded-md border bg-white` wrapper classes.
- List screens must use consistent container structure with `space-y-6` class only, avoiding `container mx-auto py-6` or similar layout containers that create padding inconsistencies.
- Primary name/title columns in data tables must be clickable links to detail pages using `<Link>` component with `hover:underline` styling for consistent navigation patterns.
- All pages must include breadcrumbs navigation using the Breadcrumbs component with consistent styling (`border-b bg-muted/10 px-6 py-3`) to show the current page hierarchy and enable easy navigation back to parent pages.
- Header component must use background color #b4baf0 (darker nuance of eef1fe) with shadow-sm class for consistent visual branding across the application.
- Sidebar and breadcrumbs components must include shadow-sm class for consistent subtle depth across navigation elements.
- Breadcrumb components must use `inline-flex items-center` classes to ensure proper alignment of icons and text within breadcrumb links and pages.
- Pages must not include redundant "Back to xxx" buttons when breadcrumbs provide hierarchical navigation - breadcrumbs replace the need for individual back buttons.
- Main content area (excluding breadcrumbs) must use a radial gradient background starting from top left: radial-gradient(ellipse at top left, #e0e7ff 0%, #e5e7eb 40%, #ffffff 80%) for enhanced visual appeal.