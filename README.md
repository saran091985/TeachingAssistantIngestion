# Teaching Assistant Ingestion

This project facilitates the extraction of knowledge from uploaded textbooks and the automated building of vector stores to power a Teaching Assistant application. It provides a Gradio-based desktop interface to manage document parsing (using Azure Content Understanding), splitting, caching, and vector persistence for Retrieval-Augmented Generation (RAG).

## How it Works

The ingestion pipeline can be run from the Gradio UI using `uv run main.py`. The interface allows you to select subjects, choose between target vector databases (Qdrant or Chroma), manage data caching, and define custom collection names.

Below is an overview of how the system handles different edge cases and configurations during its operation:

### 1. Uploading PDFs

- **If a file is attached (And "Use existing cache" is False):** 
  The system will process the raw PDF using Azure Content Understanding. It identifies the document text, extracts the content page by page, and converts the content into structured document chunks. These extracted pages are then saved directly to your Cache under the specified `.json` path (e.g. `Data/cache/maths_pages.json`).
  
- **If a file is NOT attached:**
  By default, the UI will throw a validation error: `"Error: Please upload PDF files or check 'Use existing cache'."`
  However, if you check **"Use existing cache"** without attaching a PDF, the pipeline skips the Azure parsing phase entirely. It will look for the JSON cache file mapped to the designated path and directly load the existing document pages to perform document splitting and vector encoding.

### 2. Vector Database Behaviors

The system supports pushing vectorized knowledge to either Qdrant or Chroma databases. It manages existing data as follows based on the state of the database:

- **Qdrant (Cloud Vector Store):**
  If the `collection_name` (e.g., `maths-textbook`) already exists in Qdrant, the pipeline will **do nothing** and simply use the existing collection rather than appending/upserting new vectors. It will not destroy or overwrite the previously stored knowledge.

- **Chroma (Local Vector Store):**
  If localized vectors already exist in the target directory (e.g., `Data/vectorstores/maths`), the Gradio UI will throw a `FileExistsError` halting the operation to prevent you from accidentally overwriting your local data. To deliberately overwrite existing documents in Chroma, you must explicitly check the **"Force Rebuild Vector Store"** setting on the interface, which deletes the old directory and creates a new one from scratch.

### 3. Cache Settings

When textbooks are processed from PDF format, their raw document representation is serialized to a JSON array for efficiency.

**If the `maths_pages.json` file already exists on your path and a NEW PDF file is uploaded:**
The system is designed to preserve your extracted content. Instead of overwriting the previous cache file, it will read the existing JSON contents, serialize the newly uploaded PDF document into the same format, and **append the new pages to the existing file**, ensuring that different files processed iteratively stay cached within the same structured payload.
