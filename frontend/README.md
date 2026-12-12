# Fahm (فهم), frontend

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
| `app/setup` | First opening: the parent describes the child and chooses the PIN |
| `app/child` | Child's screens: talk, day, play, stories, photos |
| `app/parent` | Adult area, behind the PIN (`components/gate.tsx`) |
| `lib/store.ts` | Everything saved on the device |
| `lib/sync.ts` | The only code that sends the profile and events to the server |
| `lib/words.ts` | Words, pages and their fixed places |
| `scripts/make-audio.mjs` | Records the built-in words with the two Azure voices. Run it after changing a word or a story |
| `scripts/make-mascot.mjs` | Recolours the fennec |

## Rules

- Health answers (`child.health`) stay on the device. Never add them to `profileForServer`.
- A word never changes place on its page. Hiding a word leaves its place empty.
- The fennec never goes on the talking board or next to a question.
- All text is Derja.
