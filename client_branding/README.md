# Client branding (is client ka naam aur logo)

Is folder ki 2 files exe mein bundle hoti hain:

- `config.json`  : school ka name, tagline, address, phone, email, principal, currency.
                   `exe_name` = exe file ka naam (bina spaces, jaise AlNoorSchool).
- `logo.png`     : school ka logo (square PNG behtar hai).
- `icon.ico`     : (optional) exe file ka icon. Na ho to logo.png se khud ban jata hai.

Naye client ke liye sirf in files ko badlein, code nahi.

Ye branding sirf PEHLI BAAR chalne par profile mein bharti hai. Uske baad client
School Profile se jo badle, wo nahi mitayegi.

## Desktop shortcut
Exe pehli baar chalne par Desktop par school ke naam ka shortcut (exe wale icon ke sath)
khud ban jata hai. Client exe ko kisi fixed folder mein rakhe (jaise C:\SchoolApp), Downloads
mein nahi; exe move ho to agli run par shortcut naye path ke sath dobara ban jata hai.

## LAN mode (ek se zyada PC)

`config.json` mein `"lan_mode": true` karein. Exe sirf MAIN PC par chalegi; baqi PCs browser mein
main PC ka address kholte hain (sidebar ke neeche likha hota hai, aur `SchoolManagementData\LAN_ADDRESS.txt` mein bhi).
Main PC par pehli run par Windows ek baar "Yes" poochega (firewall). Sab PC ek hi network par hon.
`"lan_mode": false` (default) = sirf usi PC par chalta hai.

`admin_password`: pehle login ka password. Khali chor dein to LAN mode mein random password
ban kar message mein dikhta hai (aur `FIRST_LOGIN.txt` mein save hota hai); single-PC mein admin123.
