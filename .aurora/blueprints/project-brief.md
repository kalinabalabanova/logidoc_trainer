# Project Brief

This project's purpose is to create a platform which can manage a uploaded files library and process them using LLM models. 
The model should extract the filetype from the file (recognize its purpose) and match it to an existing database of file types. Then when the matching type is found, extract the information to fill in a meta information template linked to this filetype. 
The platform will provide api keys to client apps to upload files to the platform and retrieve the processed information. The clientapps can be allowed to manage different document types depending on their api key and purpose.