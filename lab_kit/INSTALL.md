# PIPEMEMORY lab kit: start without a terminal

PIPEMEMORY runs on your computer. After the first setup, it needs **no internet**.
You do not type commands. You double-click one file.

## 1. What to download

1. **PIPEMEMORY**: download the ZIP from `https://github.com/SahilGBhuva/pipememory` (green **Code** button, then **Download ZIP**). If pull request #14 is not merged yet, open `https://github.com/SahilGBhuva/pipememory/pull/14` and choose branch `freebuff/real-data-safety-fixes` in the green **Code** button. Unzip it to a simple place, such as your Desktop.
   Before the merge of pull request #14, the ZIP name is `pipememory-freebuff-real-data-safety-fixes.zip`.
   After the merge, the ZIP name is `pipememory-main.zip`.
   The ZIP holds 362 files. Its short build ID (the commit) is in `.git_archival.txt` inside the ZIP and in the app footer.
   The download page shows the size and SHA-256 for the file you download.
2. **Python 3.12**: open `https://www.python.org/downloads/` and download Python 3.12.
   Run the installer. On Windows, tick **Add python.exe to PATH** on the first screen.
   On macOS, open the `.pkg` file and follow the installer.
   You need Python **3.12**. Other versions are not tested.

You need internet once, for these downloads and the first start.
After that, PIPEMEMORY works with the network cut.

## 2. How to start it

1. Open the extracted PIPEMEMORY folder (its name starts with `pipememory-`), then the `lab_kit` folder inside it.
2. Double-click the Start file for your computer:
   - **Windows**: `Start PIPEMEMORY.bat`
   - **macOS**: `Start PIPEMEMORY.command`
   - **Linux**: `Start PIPEMEMORY.sh`
3. On Windows, if a security box appears, click **More info**, then **Run anyway**.
   On macOS, if the file will not open, right-click it, choose **Open**, then click **Open** again.
4. The first start sets up a private Python folder and installs the needed packages.
   This can take a few minutes. Keep the black window open.
5. A browser window opens the app. If it does not open, type the address shown in the black window:
   `http://localhost:8000/app`

If the Start file does nothing, open a terminal in the extracted PIPEMEMORY folder (its name starts with `pipememory-`) and run `python3.12 lab_kit/run_local.py` (macOS/Linux) or `py -3.12 lab_kit\run_local.py` (Windows).
Close the black window to stop PIPEMEMORY.

## 3. With no internet

All fonts and chart files are inside the `web` folder. No page asks another website for a file.
This was checked with all outside requests blocked: EPA, Custom and Field charts draw;
**Export plan** downloads; **Report** opens (header button next to **Save case**; **Print report** in step 3 does the same);
bad input shows its refusal; **Check this copy** runs four cases.

- [ ] System print dialog: not checked yet after **Report** opens the report.

To hand a case to another lab, click **Save case** in the app header, choose a clear file name, and save the one plain-text `.json` file. Send that file by email or file sharing. The other lab clicks **Open case** in the header, picks the file, and the app restores the inputs and options and runs the forecast again. The case opens with no build line when the reopened numbers match the saved numbers inside 0.1%: every quantile, `p_exceed` and every plan row. If any saved number differs by more than 0.1%, it opens with one line that names both builds and the largest difference. A damaged or out-of-range file is refused with the bad field and its allowed range, before the page changes, and shows no build line. The **Report** page works for an opened case too, and its footer names the build that made the case file and the build that reran and printed it.

## 4. If port 8000 is already used

Port 8000 is the default. If another program uses it, the Start file uses port **8010** instead.
If 8010 is busy, it tries 8011, 8012, and so on.
The black window shows the address to use, for example `http://127.0.0.1:8010/app`.
The browser opens that address. Do not type port 8000 by hand then.
To use port 8000 again, close the other program that uses it, then start PIPEMEMORY again.

## 5. Check this copy and send feedback

In the app header, click **Check this copy**. All four lines must say **PASS**.
The footer shows the version and the short build ID (7 letters or numbers).

If a line says **FAIL**, the page starts with: `This copy may be broken.`
Send back these four things: the failing case line, the version in the footer,
the build ID in the footer, and a screenshot of the page.

This page does not use or change your data. Your Custom data stays on your computer.
PIPEMEMORY is decision support only. It does not certify water as safe.

## 6. Checks in this build

The full test suite passed: 425 passed, 2 expected failures (xfailed), 1 warning.
The JavaScript syntax check passed for all 6 files in `web/js`.
`/selfcheck` passed all 4 cases.
The ZIP holds 362 files. Its short build ID (the commit) is in `.git_archival.txt` inside the ZIP and in the app footer.
The download page shows the size and SHA-256 for the file you download.
The full test suite also passed from an unzipped copy of that ZIP: 425 passed, 2 expected failures (xfailed), 1 warning.
