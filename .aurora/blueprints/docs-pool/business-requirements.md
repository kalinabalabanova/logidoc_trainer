# Initial project notes

## Widget Component

It must present a widget react component for uploading documents, embeddable in host apps. The widget should provide a button for browsing a file from the file system and a button to trigger the device camera (if the device has one). Once the file or picture is selected, the widget must upload the file in the corresponding folder from the structure below:

The files are stored in a google cloud bucket. The files are grouped by application (app). Each application must have either Organization related files, person/user related files or a mix of both. 

Bucket Folder Structure - Example:

Application 1
	| - Organizations
		| - Org 1
			| - file 1
			| - file 2
	| - People
		| - Person 1
			| - file 1
			| - file 2
Application 2
	| - Organizations
		| - Org 1
			| - file 1
			| - file 2
	| - People
		| - Person 1
			| - file 1
			| - file 2

Application 1 and 2 are application instances (guids).
"Organizations" and "People" folder names under the application guid named folder are hardcoded.
Org x and Person x are folders named after guids of the corresponding people and organizations.
File names are guids. When a file is uploaded we need to add the original filename, user uploaded and other stuff as meta information of the bucket record.


Matching and Extraction Service

Once the file is uploaded the matching service must receive a message which would trigger a process which provides the file to a LLM which inspects it and finds its type. After the type is retrieved the service finds the corresponding template from the metadata templates database and fills it in with data extracted from the file. Then saves the metadata into a database.


UI Flow

The functionality should be implemented using a multi-step Wizard. The Wizard wrapper should be its own frontend component, with the Widget Tester responsible for injecting it.

Step 1 – File Upload (Widget Tester)
The user uploads a file. Once the upload is successful, the Next button becomes enabled, allowing the user to proceed to Step 2.

Step 2 – Analyse with AI Agent
Display a centered Analyse button. When clicked, it calls the AI agent at the /analyse endpoint with the already uploaded file from Step 1. After receiving a response, the Next button becomes enabled.

Step 3 – Extracted Data
The response from Step 2 should be displayed in JSON format.

Navigation Controls:

Each step should have a Next button.

Step 2 should have both Back and Next buttons.

The final step should have a Finish button instead of Next.