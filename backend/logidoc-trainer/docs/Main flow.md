1️⃣ Upload and Ingestion

Receive file upload request from client app.

Validate API key and link upload to app_id.

Save file metadata in the document table (filename, timestamp, app_id).

Store the file in the storage bucket.

2️⃣ AI Extraction

Send the uploaded file to the LLM / Vertex model.

Extract structured JSON (key–value pairs).

Save the raw extracted JSON to document.extracted_data.

3️⃣ Document Type Detection

Analyze extracted data to determine document type (invoice, contract, PO, etc.).

Check if a template exists for this type:

Template exists → load it.

Template does not exist → create a new sub-template inheriting from the base template.

Record template_id for linking to this document.

4️⃣ Field Mapping Initialization

Load canonical registry (canonical_field) and synonym table (field_synonym).

Initialize containers:

canonical_data → fields recognized in canonical registry

custom_fields → unknown or unmapped fields

5️⃣ Field Mapping Process

Iterate over each field in extracted_data:
a. If field exists in canonical registry → add to canonical_data.
b. Else if field exists in synonym table → map to canonical key and add to canonical_data.
c. Else → add to custom_fields (unknown field).

6️⃣ Sub-Template Enrichment

For each field in custom_fields:
a. If the field is not already in the template’s custom_fields → add it.
b. Save updated template back to document_template.

The template is now extended automatically for future documents.

7️⃣ Store Processed Document

Save final processed data in the document table:

canonical_data

custom_fields

template_id

ts_processed timestamp

Mark document as processed = TRUE.

8️⃣ Continuous Schema Learning

Analyze all recently processed documents.

Count occurrences of each custom field across document types.

Identify high-frequency custom fields for potential promotion to canonical.

9️⃣ Field Promotion to Canonical

For each field selected for promotion:

Add entry in canonical_field.

Add synonyms linking old custom names to canonical key.

Update all affected templates:

Remove promoted field from custom_fields.

Add it to canonical_fields.

Update updated_at timestamp.

🔟 Historical Data Alignment (Optional)

For documents containing promoted fields in custom_fields:

Move field values to canonical_data.

Remove from custom_fields.

Update document record.

Increment registry_version.

1️⃣1️⃣ Ongoing Learning

Continuously monitor new uploads for unknown fields.

Auto-extend templates with new custom fields.

Promote frequently appearing fields to canonical.

Maintain backward compatibility via synonyms.

✅ Summary Flow

Upload → AI Extraction → Document Type Detection
         ↓
Field Mapping Initialization → Field Mapping Process
         ↓
Sub-Template Enrichment → Store Processed Document
         ↓
Continuous Schema Learning → Field Promotion → Historical Data Alignment
         ↓
Ongoing Learning & Template Evolution


This order ensures that:

Field mapping happens before template extension, so you only add truly unknown fields.

Templates evolve incrementally without breaking existing documents.

Canonical registry is updated after observing patterns, maintaining a clean unified schema.


1️⃣ Upload and Ingestion

Receive file upload from client app.

Validate api_key and associate with app_id.

Save to document table:

document_id (new UUID)

filename

template_id → initially null or linked to base template

ts_uploaded

extracted_data → initially empty (will fill after AI extraction)

Store file in storage bucket.

Save point: minimal document record exists to track upload.

2️⃣ AI Extraction

Send the file to Vertex / LLM for field extraction.

Receive JSON output with all key-value pairs.

Update document.extracted_data with the raw JSON.

Save point: raw extraction is stored before mapping.

3️⃣ Document Type Detection

Detect document type (e.g., invoice).

Check if a template exists in document_template:

If template exists: load it.

If template does not exist:

Create a new sub-template that inherits from base_contract.

Save new template in document_template.

Optionally link to apps in app_document_template.

Record template_id in the document.

Save point: document.template_id now points to the relevant template.

4️⃣ Field Mapping Initialization

Load canonical registry (canonical_field).

Load synonyms table (field_synonym).

Initialize containers:

canonical_data

custom_fields

No DB save yet — just preparing for mapping.

5️⃣ Field Mapping Process

Iterate over each field in document.extracted_data:

If field exists in canonical registry → map to canonical_data.

If field matches synonym → map to canonical key in canonical_data.

Else → mark as custom, add to custom_fields.

No DB save yet — just preparing structured data.

6️⃣ Sub-Template Enrichment

For each field in custom_fields:

Check if field already exists in template.document_schema.custom_fields.

If not → add field to custom_fields array in the template JSON.

Update template in document_template if new fields were added.

Save point: template now reflects all new custom fields for this document type.

7️⃣ Store Processed Document

Update document record with processed data:

canonical_data → mapped known fields

custom_fields → remaining unknowns

template_id → linked template

ts_processed → current timestamp

registry_version → current version of canonical registry

Save point: document is fully processed and mapped.

8️⃣ Continuous Schema Learning

Track frequency of fields in custom_fields across documents.

Identify high-frequency or cross-type fields → candidates for promotion.

No immediate save — these are analytics/statistics, used later for promotion.

9️⃣ Field Promotion to Canonical

For each field to be promoted:

Insert into canonical_field.

Insert synonyms into field_synonym.

Update templates that contain this field:

Remove from custom_fields.

Add to canonical_fields.

Update updated_at timestamp.

Save point: canonical registry updated; templates updated.

🔟 Historical Data Alignment (Optional)

For older documents containing the promoted field in custom_fields:

Move values to canonical_data.

Remove from custom_fields.

Update document record.

Increment registry_version.

Save point: all historical documents aligned with canonical schema.

1️⃣1️⃣ Ongoing Learning

Continue monitoring documents for new unknown fields.

Automatically enrich templates and promote fields as needed.

Maintain backward compatibility via synonyms.

Save point: occurs in subsequent uploads — dynamic evolution.

✅ Key Observations
Step	What is Saved to DB	Table
Upload	document_id, filename, ts_uploaded, template_id	document
AI Extraction	extracted_data	document
Template Creation	New template record	document_template (and optionally app_document_template)
Field Mapping	None yet — preparation step	N/A
Template Enrichment	Updated document_schema (add custom fields)	document_template
Store Processed Document	canonical_data, custom_fields, ts_processed, registry_version	document
Canonical Promotion	New canonical_field, field_synonym; update templates	canonical_field, field_synonym, document_template
Historical Alignment	Move promoted fields to canonical_data	document


Example: Existing Sub-Template + New Custom Fields
Setup

Existing Sub-Template (invoice_template)

{
  "template_id": "TEMPLATE_INVOICE_UUID",
  "document_type": "invoice",
  "document_schema": {
    "sections": {
      "core_fields": ["contract_id","contract_type","title"],
      "financial_terms": ["financial.amount","financial.currency","financial.discount"],
      "miscellaneous": ["custom_fields"]
    },
    "mandatory_fields": ["contract_id","title","financial.amount"]
  },
  "custom_fields": ["payment_terms"]  <-- current known custom field
}


Canonical Fields / Synonyms already exist (as per your SQL example).

New uploaded invoice (invoice3.pdf) has the following extracted data:

{
  "invoice_total": 6200,
  "currency": "USD",
  "vendor_name": "Gamma Inc",
  "invoice_date": "2025-10-10",
  "early_payment_bonus": "5%",
  "late_fee": "50 USD"
}


Notice: early_payment_bonus and late_fee are new custom fields for this template.

Step-by-Step Execution
1️⃣ Upload and Ingestion

Action:

Insert minimal document record.

DB before AI extraction:

document_id	template_id	filename	extracted_data	canonical_data	custom_fields	ts_uploaded	ts_processed
DOC_UUID	TEMPLATE_INVOICE_UUID	invoice3.pdf	{}	{}	{}	now()	NULL

Only metadata saved, no extracted data yet.

2️⃣ AI Extraction

Action:

Run AI/LLM → extracted_data is populated.

DB after extraction:

extracted_data:
{
  "invoice_total": 6200,
  "currency": "USD",
  "vendor_name": "Gamma Inc",
  "invoice_date": "2025-10-10",
  "early_payment_bonus": "5%",
  "late_fee": "50 USD"
}


canonical_data and custom_fields still empty.

3️⃣ Document Type Detection

Action:

Type detected = invoice.

Sub-template exists (invoice_template), linked via template_id.

Template not created; linked to document.

4️⃣ Field Mapping Initialization

Action:

Load canonical_field and field_synonym tables.

Initialize canonical_data = {}, custom_fields = {}.

5️⃣ Field Mapping Process

Mapping logic:

Extracted Field	Canonical?	Synonym?	Result
invoice_total	no	yes (financial.amount)	canonical_data["financial.amount"] = 6200
currency	no	yes (financial.currency)	canonical_data["financial.currency"] = "USD"
vendor_name	no	yes (party.name)	canonical_data["party.name"] = "Gamma Inc"
invoice_date	no	yes (contract.effective_date)	canonical_data["contract.effective_date"] = "2025-10-10"
early_payment_bonus	no	no	custom_fields["early_payment_bonus"] = "5%"
late_fee	no	no	custom_fields["late_fee"] = "50 USD"

DB intermediate (after mapping but before template update):

canonical_data:
{
  "financial.amount": 6200,
  "financial.currency": "USD",
  "party.name": "Gamma Inc",
  "contract.effective_date": "2025-10-10"
}

custom_fields:
{
  "early_payment_bonus": "5%",
  "late_fee": "50 USD"
}

6️⃣ Sub-Template Enrichment

Action:

Check new custom_fields against template schema (custom_fields array = ["payment_terms"]):

early_payment_bonus → not present → add to template.

late_fee → not present → add to template.

Updated template in document_template:

document_schema:
{
  "sections": {
    "core_fields": ["contract_id","contract_type","title"],
    "financial_terms": ["financial.amount","financial.currency","financial.discount"],
    "miscellaneous": ["custom_fields"]
  },
  "mandatory_fields": ["contract_id","title","financial.amount"],
  "custom_fields": ["payment_terms", "early_payment_bonus", "late_fee"]
}


Template now includes the new custom fields.

7️⃣ Store Processed Document

Action:

Update document record with processed data.

DB after save:

canonical_data:
{
  "financial.amount": 6200,
  "financial.currency": "USD",
  "party.name": "Gamma Inc",
  "contract.effective_date": "2025-10-10"
}

custom_fields:
{
  "early_payment_bonus": "5%",
  "late_fee": "50 USD"
}

template_id: TEMPLATE_INVOICE_UUID
ts_processed: now()
registry_version: "v1.0"

8️⃣ Continuous Schema Learning

Action:

Count usage of early_payment_bonus and late_fee.

Track frequency to decide later if promotion to canonical is needed.

No DB changes yet.

9️⃣ Field Promotion to Canonical (Future Step)

Scenario: Suppose after 5 invoices, early_payment_bonus becomes frequent:

Insert into canonical_field:

('financial.bonus', 'Early payment bonus', 'financial_terms')


Insert synonym:

('early_payment_bonus','financial.bonus')


Update all templates: remove early_payment_bonus from custom_fields, add to canonical_fields.

Optionally, update historical documents: move values from custom_fields → canonical_data.

🔟 Historical Data Alignment (Optional)

Action: For invoices with early_payment_bonus in custom_fields:

canonical_data["financial.bonus"] = "5%"
custom_fields.remove("early_payment_bonus")

1️⃣1️⃣ Ongoing Learning

Monitor future uploads.

Promote other frequent fields (late_fee?) to canonical over time.

Templates auto-extend dynamically for new fields.

✅ Result after this run:

Sub-template is extended with new custom fields: early_payment_bonus and late_fee.

Document record contains mapped canonical_data and remaining custom_fields.

Template evolution preserves backward compatibility.

Canonical registry and synonyms allow automatic future mapping.