import os

# Configuration
OUTPUT_FILE = "project_context.txt"
EXCLUDED_DIRS = {
    ".git", ".venv", "venv", "__pycache__", ".idea", ".vscode", 
    "dist", "build", "node_modules", ".gemini", "artifacts", "brain"
}
EXCLUDED_EXTENSIONS = {
    ".db", ".sqlite", ".pyc", ".exe", ".dll", ".so", ".zip", ".tar", ".gz", 
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".mp3", ".wav", ".pkl", 
    ".bin", ".dat", ".log", ".webp"
}

def is_excluded(path):
    parts = path.split(os.sep)
    for part in parts:
        if part in EXCLUDED_DIRS:
            return True
    return False

def generate_tree(startpath):
    tree_str = "PROJECT STRUCTURE:\n"
    for root, dirs, files in os.walk(startpath):
        # Filter dirs in-place
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
        
        level = root.replace(startpath, '').count(os.sep)
        indent = ' ' * 4 * (level)
        tree_str += '{}{}/\n'.format(indent, os.path.basename(root))
        subindent = ' ' * 4 * (level + 1)
        for f in files:
            _, ext = os.path.splitext(f)
            if ext.lower() not in EXCLUDED_EXTENSIONS:
                tree_str += '{}{}\n'.format(subindent, f)
    return tree_str

def export_project():
    root_dir = os.getcwd()
    
    with open(OUTPUT_FILE, "w", encoding="utf-8") as outfile:
        # 1. Write Project Structure
        print("Generating file tree...")
        tree = generate_tree(root_dir)
        outfile.write(tree)
        outfile.write("\n" + "="*80 + "\n\n")
        
        # 2. Write File Contents
        print("Exporting file contents...")
        file_count = 0
        
        for root, dirs, files in os.walk(root_dir):
            # Filter dirs
            dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS]
            
            for file in files:
                file_path = os.path.join(root, file)
                rel_path = os.path.relpath(file_path, root_dir)
                _, ext = os.path.splitext(file)
                
                if is_excluded(rel_path) or ext.lower() in EXCLUDED_EXTENSIONS:
                    continue
                    
                # Skip the output file itself and this script
                if file == OUTPUT_FILE or file == "export_project.py":
                    continue

                try:
                    with open(file_path, "r", encoding="utf-8") as infile:
                        content = infile.read()
                        
                    outfile.write(f"FILE_PATH: {rel_path}\n")
                    outfile.write("-" * 20 + "\n")
                    outfile.write(content)
                    outfile.write("\n\n" + "="*80 + "\n\n")
                    file_count += 1
                    
                except UnicodeDecodeError:
                    print(f"Skipping binary file: {rel_path}")
                except Exception as e:
                    print(f"Error reading {rel_path}: {e}")

    print(f"✅ Export complete! {file_count} files saved to: {os.path.abspath(OUTPUT_FILE)}")
    print(f"File size: {os.path.getsize(OUTPUT_FILE) / (1024*1024):.2f} MB")

if __name__ == "__main__":
    export_project()
