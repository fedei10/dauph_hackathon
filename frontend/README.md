# Fahm (فهم), frontend

The whole project is described in the [main README](../README.md).

Talking board in Tunisian Derja for children who speak little or not at all. Next.js 16, right-to-left, works offline once installed.

## Run

```bash
npm ci
npm run dev
```

`.env.local` (not committed):

```
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=
CLERK_SECRET_KEY=
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
```

The backend is optional: «نجرّب توّا» skips the account and everything except AI plans and new voices works on the device alone. The offline cache is only active after `npm run build && npm start`.

## Where things are

| Path | What |
| --- | --- |
| `app/page.tsx`, `app/fr`, `app/en` | Landing page in Derja, French and English. Families already set up go from `/` to `/child` |
| `lib/landing/config.ts` | Demo video, partner contact and team names for the landing page |
| `lib/landing/copy.ts` | Landing page texts |
| `app/setup` | First opening: the parent describes the child and chooses the PIN |
| `app/child` | Child's screens: talk, day, play, stories, photos |
| `app/parent` | Adult area, behind the PIN (`components/gate.tsx`) |
| `lib/store.ts` | Everything saved on the device |
| `lib/sync.ts` | The only code that sends the profile and events to the server |
| `lib/words.ts` | Words, pages and their fixed places |
| `lib/show.ts` | «ورّيني» camera game: the objects it knows and how it looks for them |
| `public/assets/vision` | Object recognition, on the phone. `wide.js`: SigLIP, 65 words, needs a graphics chip. `worker.js`: MediaPipe, 8 words, every phone |
| `public/audio/yasmin` | The app's voice: every built-in word and sentence |
| `scripts/audio-list.mjs` | Lists the words Yasmin still has to record. Run it after changing a word or a story |
| `scripts/cut-audio.py` | Cuts one ElevenLabs recording into the word files. Needs `ffmpeg` |
| `scripts/make-mascot.mjs` | Recolours the fennec |

## Rules

- Health answers (`child.health`) stay on the device. Never add them to `profileForServer`.
- A word never changes place on its page. Hiding a word leaves its place empty.
- The fennec never goes on the talking board or next to a question.
- All text is Derja, except the French and English landing pages.
- Camera pictures are never saved or sent. MediaPipe reports usage to Google, so `worker.js` and the policy in `next.config.ts` block every outside address. Keep both.
- Phones only open the camera on an `https` address (`localhost` works too).
- Files under `/assets` and `/audio` stay in the offline cache. After changing one, change the cache name in `public/sw.js`.
- The SigLIP model (55 MB) is not in git: `scripts/copy-vision.mjs` downloads it before the first `dev` or `build`. Without it the camera game keeps its 8 words.
- `words.json` and `words.bin` go together: one row of `words.bin` per word. Only add a word to `ask` after testing it on photos.
