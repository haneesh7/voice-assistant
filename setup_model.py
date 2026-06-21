import os
import sys
import urllib.request
import zipfile
import shutil

MODEL_URL = "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"
ZIP_NAME = "vosk-model-small-en-us-0.15.zip"
EXTRACTED_DIR = "vosk-model-small-en-us-0.15"
TARGET_DIR = "model"

def report_progress(block_num, block_size, total_size):
    read_so_far = block_num * block_size
    if total_size > 0:
        percent = min(100, read_so_far * 100 / total_size)
        sys.stdout.write(f"\rDownloading model: {percent:.1f}% ({read_so_far / (1024*1024):.1f} MB of {total_size / (1024*1024):.1f} MB)")
        sys.stdout.flush()
    else:
        sys.stdout.write(f"\rDownloading model: {read_so_far / (1024*1024):.1f} MB")
        sys.stdout.flush()

def main():
    # If the target directory already exists and contains model files, skip
    if os.path.exists(TARGET_DIR) and os.path.exists(os.path.join(TARGET_DIR, "am", "final.mdl")):
        print(f"Vosk model is already installed in folder '{TARGET_DIR}'. Setup complete!")
        return

    # Create target directory parent if not exists
    os.makedirs(os.path.dirname(os.path.abspath(TARGET_DIR)), exist_ok=True)

    print("Checking for local model files...")
    
    # 1. Download zip file if not exists
    if not os.path.exists(ZIP_NAME):
        print(f"Downloading from {MODEL_URL}...")
        try:
            urllib.request.urlretrieve(MODEL_URL, ZIP_NAME, report_progress)
            print("\nDownload completed successfully.")
        except Exception as e:
            print(f"\nError downloading the model: {e}")
            print("Please download it manually from https://alphacephei.com/vosk/models and extract it to a 'model' folder.")
            sys.exit(1)
    else:
        print(f"Found existing zip file: {ZIP_NAME}. Skipping download.")

    # 2. Extract zip file
    print("Extracting model archive...")
    try:
        with zipfile.ZipFile(ZIP_NAME, 'r') as zip_ref:
            zip_ref.extractall(".")
        print("Extraction complete.")
    except Exception as e:
        print(f"Error extracting zip file: {e}")
        sys.exit(1)

    # 3. Rename/Move folder
    print(f"Moving extracted model folder to '{TARGET_DIR}'...")
    try:
        if os.path.exists(TARGET_DIR):
            shutil.rmtree(TARGET_DIR)
        
        if os.path.exists(EXTRACTED_DIR):
            os.rename(EXTRACTED_DIR, TARGET_DIR)
            print(f"Successfully configured model in '{TARGET_DIR}' directory.")
        elif os.path.exists("model"):
            print("Model folder already exists in the correct location.")
        else:
            # Maybe the zip had a different folder name?
            # Let's search for a folder starting with vosk-model
            folders = [f for f in os.listdir(".") if os.path.isdir(f) and f.startswith("vosk-model")]
            if folders:
                os.rename(folders[0], TARGET_DIR)
                print(f"Renamed folder {folders[0]} to {TARGET_DIR}.")
            else:
                raise FileNotFoundError("Could not find extracted model directory.")
    except Exception as e:
        print(f"Error setting up model directory: {e}")
        sys.exit(1)

    # 4. Cleanup ZIP
    try:
        print("Cleaning up temporary zip file...")
        os.remove(ZIP_NAME)
        print("Cleanup complete.")
    except Exception as e:
        print(f"Warning: Could not remove zip file: {e}")

    print("Offline Speech Model Setup Finished Successfully!")

if __name__ == "__main__":
    main()
