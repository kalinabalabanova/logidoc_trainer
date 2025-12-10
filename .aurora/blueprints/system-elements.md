# System Elements

## Storage

**Documents database** -  NoSQL database storing extracted files meta information (filled json templates). Instance name: chronodocs-docs-db

**Documents bucket** - GCP storage bucket which stores uploaded files binary data + basic meta informaton. Instance name: chronodocs-docs-bucket

**Chronodocs database** - Postgresql relational database. Instance name: chronodocs-main-db


## Services

**logidoc-trainer** - A local Python command line tool for extracting canonical and custom fields from documents. It uses ChatGPT API for local document analysis. The tool reads files in a directory recursively, calls ChatGPT API to extract data and saves the results in the database. It can be run manually from the command line. The goal is to identify the document type, extract canonical fields for this document type and identify potential custom fields which might be useful for other documents for this document type. Every time it tries to store a custom field it checks if it already exists in the database and if it does it increments the appearance counter. Every time it tries to store a canonical field it checks if it already exists in the database. The flow is: 
1. read the file
2. call ChatGPT API to determine document type. if the document type does not exist in the database it creates it
3. call ChatGPT API to extract canonical fields. if the canonical field does not exist in the database it creates it
4. call ChatGPT API to extract custom fields. if the custom field does not exist in the database it creates it otherwise it increments the appearance counter
5. loop through the results and store the results in the database
The fields are grouped in sections which are determined by the AI API. The sections represent more complex objects. For example a section called "Personal Information" might contain fields like "First Name", "Last Name", "Date of Birth" etc.

**Specification**: `/backend/logidoc-trainer/docs/logidoc-trainer-spec.md`