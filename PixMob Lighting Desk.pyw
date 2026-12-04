if __name__ == "__main__":
    try:
        from bench.panel import main
    except ModuleNotFoundError as error:
        if error.name != "serial":
            raise
        from tkinter import messagebox
        messagebox.showerror("PixMob Lighting Desk", "Install pySerial first: py -m pip install pyserial==3.5")
        raise SystemExit(1) from None
    main()
