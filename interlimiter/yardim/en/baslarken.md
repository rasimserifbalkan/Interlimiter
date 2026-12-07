# Getting started

Interlimiter limits internet speed **per application** on Windows, and can cut a
program's internet access completely.

## First use

1. The **Activity** page lists the programs using the internet, with live download and
   upload speeds.
2. Select the program you want to limit and press **Rule** (or double-click the row).
3. Enter a speed for download and/or upload and press **Apply**.

You can also add a rule for a program that has not connected yet: use
**Add application…** and pick its .exe file.

## Why it asks for administrator rights

Two things need them: loading the network driver (WinDivert) and writing a system-wide
firewall rule.

## What happens when you close it

Closing the window does not quit the program: it goes to the tray and keeps applying
your limits. To quit, right-click the tray icon and choose **Exit**.
