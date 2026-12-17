# Building the Windows exe from your phone (GitHub Actions)

You never need a PC for this. GitHub's free cloud Windows machine does the
build; you just trigger it and download the finished file.

## One-time setup

1. Create a free GitHub account if you don't have one (github.com, works
   fine in the phone browser or the GitHub app).
2. Create a new **private** repository (so your code stays only yours).
3. Upload this whole project folder into that repository (the GitHub app,
   or GitHub's "Add file > Upload files" in the browser, both work from a
   phone -- upload the files/folders as a zip is not supported by the web
   uploader, so unzip first or use `git` from Termux to push it).

That's it -- the file `.github/workflows/build-exe.yml` is already in the
project, so GitHub will see it automatically once the code is pushed.

## Every time you want a new exe

1. Open the repository on GitHub (app or browser).
2. Go to the **Actions** tab.
3. Tap **"Build Windows exe"** in the left list, then **"Run workflow"**
   (or just push a code change -- it also runs automatically on every push
   to the `main` branch).
4. Wait a few minutes for it to finish (green check mark).
5. Open that run, scroll to **Artifacts**, and download
   **SchoolManagementSystem** -- it's a zip containing
   the exe named in `client_branding/config.json` (`exe_name`).
6. Send that exe to your client (WhatsApp, Google Drive, USB, etc).

## What the client does

1. Double-click the exe named in `client_branding/config.json` (`exe_name`).
2. No black window appears. The app opens automatically in its own Google
   Chrome app window, with no address bar or tabs (or in the default browser
   if Chrome is not installed), at `http://127.0.0.1:8000/`.
3. First time only: a pop-up shows the login (username `admin`, password
   `admin123`) -- tell them to change this password right away
   (sidebar > Account > Change Password).
4. All their data (students, fees, exam records, the school logo) is saved
   in a folder called `SchoolManagementData` inside their Windows user
   folder (`C:\Users\<their name>\SchoolManagementData`). This folder is
   **not** inside the exe, so replacing the exe with a newer one later
   will not delete their data -- always keep this folder backed up.
5. To stop the app, use **Exit application** at the bottom of the sidebar.
   Double-clicking the exe again while it runs just opens the browser.
   If the app ever fails to start, a pop-up appears and the details are in
   `SchoolManagementData\SchoolManagement.log`.

## Good to know

- The exe works fully offline: Bootstrap, icons and charts are bundled.
- This exe is for one PC at a time. If several office computers need it
  at once, that needs a different setup (one shared server) -- ask if you
  want that instead.
- As discussed earlier, this protects the source code from casual
  copying but is not unbreakable -- Nuitka compiles to real machine code,
  which is far harder to reverse than a plain PyInstaller build, but no
  compiled desktop software is 100% unreadable to a determined expert.

## Client branding (naam, logo, icon)

Naye client ke liye `client_branding/` folder mein `config.json` aur `logo.png`
(optional `icon.ico`) badlein, phir build chalayein. Exe ka naam, file icon,
aur pehli run par school profile (naam + logo) isi se aate hain. Details:
`client_branding/README.md`.

## Version number

Version `VERSION` file (project root) mein hai, jaise `1.0.0`. Naya update dene se pehle
isay badlein (1.0.1, 1.1.0 ...). Ye login page, sidebar ke neeche, aur exe ki
Properties > Details mein nazar aata hai.
