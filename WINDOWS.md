# PixMob Lighting Desk for Windows

Extract the whole Windows ZIP to a folder. Install Python 3.11 or newer with Tcl/Tk enabled. In PowerShell, open that folder and run:

```powershell
py -m pip install -r requirements.txt
py ".\PixMob Lighting Desk.pyw"
```

Connect a Flipper Zero with a data-capable USB cable and a microSD card. Return the handheld to its home screen and close other programs using its serial connection. The green Flipper indicator shows which port the desk opened. Choose **Reconnect Flipper** after changing devices.

Select a color or drag the wheel and release to send it. Use **Intensity**, **Solid color**, **Fade in**, **Fade out**, **Strobe**, or **Demo**. The demo lasts 60 seconds. At 32 seconds it begins six group-zero red / group-one blue exchanges. **OFF** or **Esc** stops playback and sends the dark cue.

The desktop release uses Python and pyserial. It includes the same panel and cue generator as the full research repository. For standalone handheld use, extract the separate Flipper ZIP onto the root of its microSD card. That ZIP contains `subghz/Ford_Field/Demo.sub` and eleven other lighting files.
