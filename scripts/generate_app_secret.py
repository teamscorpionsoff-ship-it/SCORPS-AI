"""Generate an application signing secret in memory for user-controlled copying."""
import secrets
import tkinter as tk


def main():
    window = tk.Tk()
    window.title('Scorpions AI — APP_SECRET_KEY')
    window.geometry('620x230')
    secret = secrets.token_hex(32)
    status = tk.StringVar(value='A new 64-character random key is ready.\nClick Copy, then paste it into Render → Environment → APP_SECRET_KEY.\nThe key is not saved to a file or printed.')
    tk.Label(window, textvariable=status, wraplength=580, pady=18).pack()
    field = tk.Entry(window, show='*', width=68)
    field.insert(0, secret)
    field.configure(state='readonly')
    field.pack(padx=20, pady=8)

    def copy():
        window.clipboard_clear()
        window.clipboard_append(secret)
        status.set('Copied. Paste into Render’s APP_SECRET_KEY value.\nKeep this window open until you have pasted it.\nDo not paste the key into chat.')

    tk.Button(window, text='Copy key for Render', command=copy).pack(pady=10)
    window.mainloop()


if __name__ == '__main__':
    main()
