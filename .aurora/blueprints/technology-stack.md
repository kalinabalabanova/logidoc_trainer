# Infrastructure

- The project uses Google Cloud (GCP) as infrastructure
- Always check the recent version of GCP documentation when writing with Google cloud specific code
- It uses GCP Cloud Storage Buckets to store uploaded files


# Backend Technology

- Use Python with most recent version of FastAPI for API backends
- Avoid using explicit versions of python packages in requirements.txt
- Check the FastAPI documentation for good practices when scaffolding the API components


# Frontend Technology

- Use most recent version of React with Vite
- Use Tailwind CSS and Shadcn UI component library for UI components.



# Databases 

- For NoSQL storage in production use GCP Firestore
- For files storage - use GCP Buckets.
- For local development use PostgreSQL database and local filesystem