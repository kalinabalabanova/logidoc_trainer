# Business Objects

Here are the business objects recognized by chronodocs


## App

The ChronoDocs platform provides features to client apps.

- app id (guid)
- app name (string) 
- api key  (string)
- enabled/disabled (bit)
- description (text)

App records are stored in the Chronodocs database chronodocs-main-db.

CREATE TABLE app (
    app_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),  -- GUID (requires pgcrypto or uuid-ossp)
    app_name VARCHAR(255) NOT NULL UNIQUE,              -- app display name
    api_key VARCHAR(128) NOT NULL UNIQUE,               -- API key (store securely!)
    is_enabled BOOLEAN NOT NULL DEFAULT TRUE,           -- enabled/disabled flag
    description TEXT                                    -- optional long text
);

## Document Type

Document type is a category of documents. It can have multiple document templates.

- document type id (guid)
- document type name (string)
- description (text)
- tags         (array of strings)

CREATE TABLE document_type (
    document_type_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),  -- GUID (requires pgcrypto or uuid-ossp)
    document_type_name VARCHAR(255) NOT NULL UNIQUE,              -- document type display name
    description TEXT,                                    -- optional long text
    tags         TEXT[] NOT NULL DEFAULT '{}'
);

CREATE TABLE app_document_type (
    app_id       UUID NOT NULL,
    document_type_id  UUID NOT NULL,
    PRIMARY KEY (app_id, document_type_id),
    CONSTRAINT fk_app
        FOREIGN KEY (app_id)
        REFERENCES app (app_id),

    CONSTRAINT fk_document_type
        FOREIGN KEY (document_type_id)
        REFERENCES document_type (document_type_id)

);

## Document Template

A JSON structure which contains important document fields for different document types. It has a set of mandatory fields and set of fields which vary depending on the document type.

Mandatory fields

- document type id (guid)
- template id (guid)
- draft        (bit)

Optional fields (json) 

... document type specific fields of various data types -  ...

CREATE TABLE document_template (
    template_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    document_type_id UUID NOT NULL,
    created_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ,
    draft           BOOLEAN NOT NULL DEFAULT FALSE,
    document_schema JSONB
);



Document template records are stored in the the Chronodocs database chronodocs-main-db.




## Document

Also known as just "file". Consists of bucket entry and a record in the documents database. Each bucket entry must be linked 1:1 to its corresponding db record, containing extracted information.


- id (guid)           (matching the uploaded filename)
- template id (guid)  (id of the recognized document type)
- filename (string)   original filename
- processed (true/false)
- ts_uploaded (datetime)
- ts_processed (datetime)
- data. - filled in template fields with data read from the file


## Canonical Field

A canonical field is a document field which should appear in all document templates of a document type.

CREATE TABLE IF NOT EXISTS public.canonical_fied
(
    id integer NOT NULL DEFAULT nextval('canonical_fied_id_seq'::regclass),
    canonical_key character varying(250) COLLATE pg_catalog."default",
    description character varying(2000) COLLATE pg_catalog."default",
    section character varying(250) COLLATE pg_catalog."default",
    created_at timestamp with time zone
)


## Custom Field

A custom field is a document field which can be added to a document template, it might appear in some document templates and not in others. The system discovers custom fields by analyzing the document templates and whenever a field exists its appearance counter is incremented. The custom fields with most appearances get promoted to canonical fields.

CREATE TABLE IF NOT EXISTS public.custom_field
(
    id integer NOT NULL DEFAULT nextval('custom_fied_id_seq'::regclass),
    key character varying(250) COLLATE pg_catalog."default",
    description character varying(2000) COLLATE pg_catalog."default",
    section character varying(250) COLLATE pg_catalog."default",
    created_at timestamp with time zone,
    appearances bigint
)


## Field Synonym

A field synonym is an alternative name for a canonical field. It is used to map different field names to the same canonical field.

CREATE TABLE IF NOT EXISTS public.fied_synonym
(
    id integer NOT NULL DEFAULT nextval('fied_synonym_id_seq'::regclass),
    canonical_key character varying(250) COLLATE pg_catalog."default",
    synonym character varying(250) COLLATE pg_catalog."default"
)