

Readme · MD
# Pinch Control AR 🤏🖥️
 
A spatial, touchless AR interface powered by Python, MediaPipe, Ursina (Panda3D), and OpenCV. Pinch Control AR lets you spawn floating video screens over your live webcam feed and grab, drag, resize, and rotate them using nothing but your hands — no mouse, no controller.
 
## 🎬 Adding Video Sources
 
You can bring content into the AR space in three ways:
 
* **Local video file** — type or paste the file path into the "ADD VIDEO" box (or use the 📁 **Browse** button to pick it from a file dialog), then press Enter or click **Add**. Most common formats (mp4, mkv, mov, avi, webm) work out of the box on Windows.
* **Your whole screen** — click **🖥 Share Screen**.
* **A specific browser window (including YouTube or any website)** — open the page in Chrome, Edge, or Opera, then click **🌐 Share Browser**. This is the way to watch YouTube or any web video in AR; there's no need to paste a video link into the "ADD VIDEO" box.
## ⚠️ Important: Python Version
**Required Python Version:** Python 3.10.x
This project is optimized for **Python 3.10**. Newer versions (like 3.12 or 3.13) may cause compatibility issues with the MediaPipe library.
 
👉 **[Download Python 3.10.11 Here (Direct Installer)](https://www.python.org/ftp/python/3.10.11/python-3.10.11-amd64.exe)**
 
> **Installation Note:** When installing Python, make sure to check the box **"Add Python to PATH"** at the bottom of the installer window.
 
## 🖐️ Controls & Gestures
 
Pinch Control AR tracks up to two hands at once through your webcam:
 
* 🤏 **Grab & Drag:** Pinch your **Thumb and Index Finger** together while pointing at a screen to grab it. Keep pinching and move your hand to drag it through space. Release the pinch to let go.
* 🤏🤏 **Resize & Rotate (Two-Handed):** While one hand is already holding a screen, pinch with your **second hand** on the same screen. Move your hands closer/further apart to **scale** it, tilt the angle between your hands to **roll** it, and move one hand forward/back relative to the other to **yaw** it left/right.
* ⌨️ **R:** Reset all screens back to their original position, scale, and rotation.
* ⌨️ **L:** Lock / unlock all screens. Locked screens can't be grabbed or moved.
* ⌨️ **Enter / "Add" button:** Add a new floating screen from the local video file path in the "ADD VIDEO" box (see above).
* 📁 **Browse button:** Open a native file picker to select a local video file instead of typing the path by hand.
* 🖥 **Share Screen button:** Capture your entire desktop as a floating AR screen.
* 🌐 **Share Browser button:** Capture your active Chrome/Edge/Opera window as a floating AR screen.
* 🖱️ **Quit:** Close the window.
## 🚀 How to Run (Easy Way)
 
1. Clone or download this repository.
2. Double-click on **`start.bat`**.
*(It will automatically create a virtual environment, install the required dependencies, and launch the application.)*
## 🛠️ How to Run (Manual Way)
 
If you prefer running it manually via the terminal:
 
1. Create a virtual environment (Python 3.10):
```bash
    python -m venv venv
```
 
2. Activate the environment:
```bash
    Windows: venv\Scripts\activate
    Mac/Linux: source venv/bin/activate
```
 
3. Install dependencies:
```bash
    pip install -r requirements.txt
```
 
4. Run the application:
```bash
    python pinch-control-ar.py
```