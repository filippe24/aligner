                    aligner
               ▓▓▓▓   ▓▓▓▓▓▓▓▓
            ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓
             

# aligner.
aligner is a Qt‑based Python application for synchronizing and inspecting time‑based data streams.  
it currently support video (mp4), audio(mp3), and motion‑capture (C3D) files, but it is designed for extendability.

### features.
- load and visualize **mp4 video**, **audio**, and **C3D mocap** files.  
- play two tracks simultaneously with frame‑accurate alignment.  
- timeline tools for shifting, trimming, and aligning tracks.  
- export alignment results (start/end times or frames) for use in external editing tools  

---

### installation (using uv).
1. clone the repository.
   ```bash
   git clone <your-repo-url>
   cd aligner
   ```
2. create and activate the virtual environment.
   ```bash
   uv venv
   .\.venv\Scripts\activate
3. install the project in editable mode.
   ```bash
   uv pip install -e .
   ```
4. install dependencies.
   ```bash
   uv sync
   ```
### running the application.
either with (after activating the virtual environment):
   ```bash
    .venv\Scripts\activate
   aligner
   ```
or
   ```bash
   uv run main.py
   ```
### exporting from vicon.
vicon exporting settings:
select the interesting objects.
![export setting for vicon](docs/vicon-export-c3d-settings.png)




                    aligner
               ▓▓▓▓   ▓▓▓▓▓▓▓▓
            ▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓▓
             


![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)
![uv](https://img.shields.io/badge/uv-powered-orange.svg)
![Platform](https://img.shields.io/badge/platform-windows-lightgrey.svg)
![License](https://img.shields.io/badge/license-MIT-green.svg)