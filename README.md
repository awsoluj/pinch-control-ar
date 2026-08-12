# Pinch Control AR 🤏🖥️

A spatial, touchless AR interface powered by Python, MediaPipe, Ursina (Panda3D), and OpenCV. Pinch Control AR lets you spawn floating video screens over your live webcam feed and grab, drag, resize, and rotate them using nothing but your hands — no mouse, no controller.

## ⚠️ Important: Python Version
**Required Python Version:** Python 3.10.x
This project is optimized for **Python 3.10**. Newer versions (like 3.12 or 3.13) may cause compatibility issues with the MediaPipe library.

👉 **[Download Python 3.10.11 Here (Direct Installer)](https://www.python.org/ftp/python/3.10.11/python-3.10.11-amd64.exe)**

> **Installation Note:** When installing Python, make sure to check the box **"Add Python to PATH"** at the bottom of the installer window.

## 🎥 FFmpeg Requirement

Playing YouTube links requires **FFmpeg** to be installed and available on your system `PATH` (used by `yt-dlp` to resolve the video stream). `start.bat` will try to install it for you automatically. If that fails:

* **Windows:** `winget install --id Gyan.FFmpeg -e` (or download from [ffmpeg.org](https://ffmpeg.org/download.html) and add the `bin` folder to your `PATH`).
* **Mac:** `brew install ffmpeg`
* **Linux:** `sudo apt install ffmpeg` (or your distro's equivalent)

Local video files don't need FFmpeg.

## 🖐️ Controls & Gestures

Pinch Control AR tracks up to two hands at once through your webcam:

* 🤏 **Grab & Drag:** Pinch your **Thumb and Index Finger** together while pointing at a screen to grab it. Keep pinching and move your hand to drag it through space. Release the pinch to let go.
* 🤏🤏 **Resize & Rotate (Two-Handed):** While one hand is already holding a screen, pinch with your **second hand** on the same screen. Move your hands closer/further apart to **scale** it, tilt the angle between your hands to **roll** it, and move one hand forward/back relative to the other to **yaw** it left/right.
* ⌨️ **R:** Reset all screens back to their original position, scale, and rotation.
* ⌨️ **L:** Lock / unlock all screens. Locked screens can't be grabbed or moved.
* ⌨️ **Enter / "Ekle" button:** Add a new floating screen by typing a YouTube link or a local video file path into the input box in the top-left corner.
* 🖱️ **Quit:** Close the window.

## 🚀 How to Run (Easy Way)

1. Clone or download this repository.
2. Double-click on **`start.bat`**.
*(It will automatically create a virtual environment, install the required dependencies, try to install FFmpeg if it's missing, and launch the application.)*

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
