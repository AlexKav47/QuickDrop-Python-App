# QuickDrop

QuickDrop is a small local file-sharing web app built with Python and Flask. It lets you upload files from your computer, generate QR codes for each file, and download them from another device on the same Wi-Fi network.

The project is designed for quick local transfers between devices without needing cloud storage, email attachments, or USB drives.

---


## Preview

![QuickDrop Preview](assets/quickdrop-preview.png)


---


## Features

- Upload files through a local web interface
- Generate QR codes for each uploaded file
- Download files from another device on the same network
- Access-code protection
- File upload history
- Delete uploaded files
- Auto-delete files after a set expiry time
- Allowed file type validation
- Configurable maximum upload size
- Clean responsive interface
- Works on desktop and mobile browsers


---


## Tech Stack

<p align="center">
  <a href="https://skillicons.dev">
    <img src="https://skillicons.dev/icons?i=python,flask,html,css,javascript" />
  </a>
</p>


---


## Project Structure

```text
quickdrop/
│
├── app.py
├── requirements.txt
├── README.md
│
├── uploads/
│
├── static/
│   └── qr_codes/
│
└── templates/
    ├── index.html
    └── login.html
