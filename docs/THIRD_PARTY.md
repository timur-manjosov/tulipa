# Fremdkomponenten im Dashboard / Third-party components in the dashboard

Alles wird mit dem Image ausgeliefert und vom eigenen Server geladen – keine CDNs, keine
externen Anfragen. / Everything ships inside the image and is served by Tulipa itself.

| Paket / Package | Version | Lizenz / Licence | Zweck / Purpose |
|---|---|---|---|
| react, react-dom | 19.3.1 | MIT | Oberfläche / UI framework |
| react-router-dom | 7.18.7 | MIT | Seitenwechsel / routing |
| recharts | 3.11.3 | MIT | Kapitalkurve (nur bei Bedarf geladen) / equity curve (lazy) |
| @fontsource-variable/google-sans | 5.3.4 | SIL Open Font License 1.1 (Schrift „Google Sans“, © 2025 The Google Sans Project Authors) | Schrift / typeface |

Die Schriftlizenz liegt im Paket (`node_modules/@fontsource-variable/google-sans/LICENSE`). Die
Symbole (`frontend/src/components/icons.tsx`) und das Y-NOT-Logo sind eigene Zeichnungen.
Build- und Testwerkzeuge (Vite, Tailwind CSS, TypeScript, ESLint, Vitest, Testing Library)
werden nicht ausgeliefert; ihre Lizenzen stehen in `frontend/package-lock.json`.
