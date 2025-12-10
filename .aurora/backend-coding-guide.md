# Backend Coding Guide

- Backend services must be placed in /backend. Each service should be placed in a separate folder named after the service itself, lower case spaces converted to dashes.
- Use REST API convention when creating backend API services.
- always ask for the name of each service you are starting
- always inspect the list of existing services to avoid duplication
- document the functions and classes
- use DRY principle
- write short and simple functions 
- do NOT use empty catch blocks in try-catch statements
- use best practices for naming convensions and folders structure for service based projects
- put the connection strings and settings in external config files. Do NOT hardcode database names, instance names, ports etc.
- always check the business objects descriptions before implementing.
- always check the architecture components description before implementing.
- write short ans simple functions. each function must do one thing only.