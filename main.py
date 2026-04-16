import gradio as gr
from pathlib import Path
from ingestion.pipeline import run_ingestion_pipeline

# Default paths
BASE_DATA_DIR = Path("Data")

def update_defaults(subject: str, vector_db: str):
    subject_slug = subject.lower().strip()
    collection_name = f"{subject_slug}-textbook"
    cache_path = str(BASE_DATA_DIR / "cache" / f"{subject_slug}_pages.json")
    chapters_path = str(BASE_DATA_DIR / "cache" / f"{subject_slug}_chapters.json")
    persist_dir = str(BASE_DATA_DIR / "vectorstores" / subject_slug)

    return (
        collection_name,
        cache_path,
        chapters_path,
        gr.update(visible=(vector_db == "chroma")),
        persist_dir
    )

def handle_vector_db_change(vector_db: str):
    return gr.update(visible=(vector_db == "chroma"))

def run_ingestion(
    pdfs,
    vector_db,
    collection_name,
    persist_dir,
    use_cache,
    cache_path,
    extract_chapters,
    chapters_path,
    force_rebuild,
    progress=gr.Progress()
):
    if not pdfs and not use_cache:
        return "Error: Please upload PDF files or check 'Use existing cache'."
    
    pdf_paths = [Path(p.name) for p in (pdfs or [])]
    
    def progress_callback(msg: str):
        progress(0, desc=msg)

    try:
        log_output = run_ingestion_pipeline(
            pdf_paths=pdf_paths,
            persist_directory=persist_dir if vector_db == "chroma" else None,
            collection_name=collection_name,
            force_rebuild=force_rebuild,
            cache_path=cache_path if cache_path else None,
            use_cache=use_cache,
            vector_db=vector_db,
            chapters_json=chapters_path if extract_chapters else None,
            progress_callback=progress_callback
        )
        return log_output
    except Exception as e:
        return f"Error during ingestion: {str(e)}"

with gr.Blocks(title="Teaching Assistant Ingestion Desktop", theme=gr.themes.Soft()) as app:
    gr.Markdown("# 📚 Teaching Assistant Data Ingestion")
    gr.Markdown("Extract knowledge from textbooks and build vector stores for the Teaching Assistant.")
    
    with gr.Row():
        with gr.Column(scale=1):
            pdfs = gr.File(label="Upload PDFs", file_count="multiple", file_types=[".pdf"])
            subject = gr.Dropdown(["Maths", "Science", "Hindi", "English"], label="Subject", value="Maths")
            
        with gr.Column(scale=1):
            vector_db = gr.Radio(["chroma", "qdrant"], label="Vector Database", value="qdrant")
            collection_name = gr.Textbox(label="Collection Name", value="maths-textbook")
            persist_dir = gr.Textbox(label="Chroma Persist Directory", value=str(BASE_DATA_DIR / "vectorstores" / "maths"), visible=False)
            
    with gr.Row():
        with gr.Column():
            gr.Markdown("### Cache Settings")
            use_cache = gr.Checkbox(label="Use existing cache", value=False)
            cache_path = gr.Textbox(label="Cache File Path", value=str(BASE_DATA_DIR / "cache" / "maths_pages.json"))
            
        with gr.Column():
            gr.Markdown("### Chapters Output")
            extract_chapters = gr.Checkbox(label="Extract Chapters to JSON", value=True)
            chapters_path = gr.Textbox(label="Chapters JSON Path", value=str(BASE_DATA_DIR / "cache" / "maths_chapters.json"))
            
    with gr.Row():
        force_rebuild = gr.Checkbox(label="Force Rebuild Vector Store", value=False)
        
    start_btn = gr.Button("🚀 Start Ingestion", variant="primary")
    
    output_log = gr.Textbox(label="Progress & Logs", lines=10, max_lines=20, interactive=False)

    subject.change(
        fn=update_defaults,
        inputs=[subject, vector_db],
        outputs=[collection_name, cache_path, chapters_path, persist_dir, persist_dir]
    )
    vector_db.change(
        fn=handle_vector_db_change,
        inputs=[vector_db],
        outputs=[persist_dir]
    )
    
    start_btn.click(
        fn=run_ingestion,
        inputs=[
            pdfs, vector_db, collection_name, persist_dir,
            use_cache, cache_path, extract_chapters, chapters_path, force_rebuild
        ],
        outputs=[output_log]
    )

if __name__ == "__main__":
    app.launch()
