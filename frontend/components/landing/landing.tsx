import Link from "next/link";
import type { Metadata } from "next";
import type { CSSProperties, ReactNode } from "react";
import { Icon } from "@/components/icon";
import { LinkBtn, Pic } from "@/components/ui";
import { DEMO_VIDEO, PARTNER_LINK, TEAM } from "@/lib/landing/config";
import { COPY, HTML_LANG, LANG_NAME, PATH, type Copy, type Lang } from "@/lib/landing/copy";
import { TILE, word } from "@/lib/words";
import { Board, Sentence } from "./board";
import { Motion } from "./motion";
import { Start } from "./start";
import "./landing.css";

// The one in components/ui.tsx is in a client file, which a server component cannot call.
const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");
const LANGS: Lang[] = ["ar", "fr", "en"];

export function landingMetadata(lang: Lang): Metadata {
  const { title, text: description } = COPY[lang].meta;
  const images = [{ url: "/assets/logo/link-preview.png", width: 1200, height: 630, alt: "Fahm فهم" }];
  return {
    title,
    description,
    alternates: { canonical: PATH[lang], languages: { ...Object.fromEntries(LANGS.map((l) => [HTML_LANG[l], PATH[l]])), "x-default": "/" } },
    openGraph: { title, description, images, type: "website" },
    twitter: { card: "summary_large_image" },
  };
}

/** A full-width band of one flat colour. */
type Hider = { mood: "hello" | "love" | "well-done"; side: "start" | "end" };
function Band({ id, tone, className, peek, children }: { id?: string; tone?: string; className?: string; peek?: Hider; children: ReactNode }) {
  return (
    <section id={id} className={cx("relative scroll-mt-4 overflow-clip", tone, tone && "border-y-3 border-ink")}>
      <div className={cx("relative mx-auto max-w-6xl px-5 py-16 sm:px-8 md:py-24", peek && "pb-36 md:pb-40", className)}>{children}</div>
      {peek && <Hide {...peek} />}
    </section>
  );
}
/** The fennec behind the bottom edge of a band. It comes up when the edge is in view and hides again after. */
function Hide({ mood, side }: Hider) {
  return (
    <div aria-hidden data-peek className="pointer-events-none absolute inset-x-0 bottom-0 mx-auto h-28 max-w-6xl">
      <div className={cx("absolute top-0 w-44", side === "start" ? "start-6 sm:start-12" : "end-6 sm:end-12")}>
        <div className="land-up"><Pic src={`/assets/mascots/fahm/${mood}.svg`} className="w-full" /></div>
      </div>
    </div>
  );
}
/** Comes in as the page scrolls to it. `i` is its place in a group: each one follows the one before. */
const rise = (i = 0) => ({ "data-rise": "", style: { "--i": i } as CSSProperties });
/** The same fennec as on the rest of the page, winking, with the name in Arabic. */
function Logo({ light }: { light?: boolean }) {
  return (
    <span role="img" aria-label="فهم" className="land-logo flex items-center gap-2">
      <Pic src="/assets/logo/head.svg" className="h-12 w-auto md:h-14" />
      <Pic src={`/assets/logo/name${light ? "-white" : ""}.svg`} className="mt-1 h-6 w-auto md:h-7" />
    </span>
  );
}
const H = ({ children, className }: { children: ReactNode; className?: string }) => (
  <h2 data-rise="" className={cx("max-w-2xl text-balance text-3xl font-bold leading-[1.4] md:text-[2.6rem]", className)}>{children}</h2>
);
const P = ({ children, className }: { children: ReactNode; className?: string }) => <p className={cx("max-w-xl text-lg leading-relaxed", className)}>{children}</p>;
const pic = (id: string, gender: "boy" | "girl" = "girl") => word(id, gender).img;

export function Landing({ lang }: { lang: Lang }) {
  const t = COPY[lang];
  return (
    <div id="top" lang={HTML_LANG[lang]} dir={lang === "ar" ? "rtl" : "ltr"} className={lang === "ar" ? "land" : "land land-ltr"}>
      <Motion />
      <a href="#main" className="sr-only start-5 top-3 z-20 rounded-xl bg-white p-3 font-bold focus:not-sr-only focus:absolute">{t.nav.skip}</a>
      <div className="relative overflow-clip border-b-3 border-ink bg-teal">
        <Header lang={lang} t={t} />
        <Hero lang={lang} t={t} />
      </div>
      <main id="main">
        <Band id="board" className="grid grid-cols-1 items-center gap-10 lg:grid-cols-2 lg:gap-16">
          <div>
            <H>{t.demo.title}</H>
            <P className="mt-4 text-soft">{t.demo.text}</P>
          </div>
          <Board lang={lang} t={t.demo} />
          {DEMO_VIDEO && <Video title={t.demo.video} />}
        </Band>

        <Band tone="bg-sun" peek={{ mood: "hello", side: "end" }} className="grid items-center gap-10 md:grid-cols-2 md:gap-16">
          <div>
            <H>{t.who.title}</H>
            <P className="mt-4">{t.who.text}</P>
          </div>
          <div>
            <h3 className="text-xl font-bold leading-relaxed">{t.who.forTitle}</h3>
            <ul className="mt-3 flex flex-col gap-3">
              {t.who.for.map((x, i) => (
                <li key={x} {...rise(i)} className="flex gap-3 text-lg font-semibold leading-relaxed">
                  <span className="mt-0.5 flex size-7 shrink-0 items-center justify-center rounded-full bg-ink text-white"><Icon name="check" size={18} /></span>
                  {x}
                </li>
              ))}
            </ul>
            <P className="mt-6">{t.who.not}</P>
          </div>
        </Band>

        <Band id="inside" peek={{ mood: "well-done", side: "start" }}>
          <H>{t.does.title}</H>
          <Doors items={t.does.items} />
          <div {...rise()} className="land-show mt-5 grid overflow-hidden rounded-3xl border-3 border-ink bg-pink md:grid-cols-2">
            <div className="p-6 sm:p-10">
              <h3 className="text-2xl font-bold leading-[1.5] md:text-3xl">{t.show.title}</h3>
              <P className="mt-3">{t.show.text}</P>
              <P className="mt-4 font-semibold">{t.show.note}</P>
            </div>
            <div aria-hidden className="flex items-center justify-center p-6 pt-0 md:p-10">
              <div className="relative flex aspect-[4/3] w-full max-w-sm items-center justify-center rounded-3xl border-8 border-ink bg-sun" data-play="">
                <Pic src={pic("cup")} className="land-cup size-3/4" />
                <span className="land-check absolute end-3 top-3 flex size-12 items-center justify-center rounded-full border-3 border-ink bg-teal"><Icon name="check" size={28} /></span>
              </div>
            </div>
          </div>
        </Band>

        <Band tone="bg-lilac-soft" peek={{ mood: "hello", side: "end" }}>
          <H>{t.start.title}</H>
          <ol className="mt-10 grid gap-10 md:grid-cols-3">
            {t.start.steps.map((s, i) => (
              <li key={s.title} {...rise(i)}>
                <Pic src={pic(["ana", "eat", "mama"][i])} size={132} className="size-33" />
                <h3 className="mt-4 text-xl font-bold leading-relaxed">{i + 1}. {s.title}</h3>
                <p className="mt-1 text-lg leading-relaxed">{s.text}</p>
              </li>
            ))}
          </ol>
        </Band>

        <Ai t={t.ai} />

        <Band id="privacy" peek={{ mood: "love", side: "end" }}>
          <H>{t.privacy.title}</H>
          <div className="mt-10 grid gap-5 md:grid-cols-2">
            <div {...rise()} className="rounded-3xl border-3 border-ink bg-teal-soft p-6 sm:p-8">
              <Icon name="lock" size={44} />
              <h3 className="mt-4 text-2xl font-bold leading-normal">{t.privacy.phone.title}</h3>
              <p className="mt-2 text-lg leading-relaxed">{t.privacy.phone.text}</p>
            </div>
            <div {...rise(1)} className="rounded-3xl border-3 border-ink bg-white p-6 sm:p-8">
              <Icon name="user" size={44} />
              <h3 className="mt-4 text-2xl font-bold leading-normal">{t.privacy.server.title}</h3>
              <p className="mt-2 text-lg leading-relaxed">{t.privacy.server.text}</p>
            </div>
          </div>
          <div className="mt-8 flex items-start gap-4">
            <span className="mt-1"><Icon name="off" size={36} /></span>
            <div>
              <h3 className="text-xl font-bold leading-relaxed">{t.privacy.never.title}</h3>
              <P className="text-soft">{t.privacy.never.text}</P>
            </div>
          </div>
        </Band>

        <Band tone="bg-sky-soft">
          <H>{t.research.title}</H>
          <ul className="mt-10 grid gap-10 md:grid-cols-3">
            {t.research.items.map((x, i) => (
              <li key={x.source} {...rise(i)} className="flex flex-col gap-3 text-lg leading-relaxed">
                {x.text}
                <a href={x.href} target="_blank" rel="noreferrer" lang="en" dir="ltr" className="inline-flex min-h-11 items-center self-start text-base font-semibold underline decoration-teal decoration-3 underline-offset-8">{x.source}</a>
              </li>
            ))}
          </ul>
          <P className="mt-10 max-w-3xl font-semibold">{t.research.note}</P>
        </Band>

        <Band id="questions" className="grid gap-8 lg:grid-cols-[1fr_2fr] lg:gap-16">
          <H>{t.faq.title}</H>
          <div className="flex flex-col divide-y-2 divide-ink/15">
            {t.faq.items.map(([q, a], i) => (
              <details key={q} {...rise(i)} className="land-fold group py-2">
                <summary className="flex min-h-14 cursor-pointer list-none items-center gap-4 text-xl font-semibold leading-relaxed [&::-webkit-details-marker]:hidden">
                  <span className="flex-1">{q}</span>
                  <span className="transition-transform group-open:rotate-45"><Icon name="plus" size={28} /></span>
                </summary>
                <p className="max-w-2xl pb-4 text-lg leading-relaxed text-soft">{a}</p>
              </details>
            ))}
          </div>
        </Band>

        <Band id="partners" tone="bg-coral-soft" peek={{ mood: "well-done", side: "end" }}>
          <H>{t.partners.title}</H>
          <P className="mt-4">{t.partners.text}</P>
          <ul className="mt-10 grid gap-8 md:grid-cols-3">
            {t.partners.items.map((x, i) => (
              <li key={x.title} {...rise(i)}>
                <h3 className="text-xl font-bold leading-relaxed">{x.title}</h3>
                <p className="mt-1 text-lg leading-relaxed">{x.text}</p>
              </li>
            ))}
          </ul>
          <div className="mt-10">
            {PARTNER_LINK ? (
              <a href={PARTNER_LINK} className="press inline-flex min-h-14 items-center rounded-2xl border-3 border-ink bg-white px-6 text-lg font-bold shadow-hard-sm">{t.partners.contact}</a>
            ) : (
              <span className="inline-flex min-h-14 items-center rounded-2xl border-3 border-dashed border-ink px-6 py-2 text-lg font-bold">{t.partners.soon}</span>
            )}
          </div>
        </Band>

        <Band>
          <H>{t.team.title}</H>
          <P className="mt-4 text-soft">{t.team.text}</P>
          {TEAM.length > 0 && (
            <ul className="mt-8 flex flex-wrap gap-x-10 gap-y-4">
              {TEAM.map((m) => (
                <li key={m.name} className="text-lg leading-relaxed"><b className="block">{m.name}</b>{m.role}</li>
              ))}
            </ul>
          )}
        </Band>
      </main>

      <section className="relative overflow-clip border-t-3 border-ink bg-teal">
        <div className="relative mx-auto flex max-w-6xl flex-col gap-8 px-5 pt-16 sm:px-8 md:flex-row md:items-end md:justify-between">
          <div className="md:pb-20">
            <H>{t.end.title}</H>
            <P className="mt-3">{t.end.text}</P>
            <Start label={t.nav.start} resume={t.hero.resume} tone="sun" className="mt-7 min-w-44" />
          </div>
          <div aria-hidden data-peek className="-mb-10 w-64 self-center md:w-80">
            <div className="land-up"><Pic src="/assets/mascots/fahm/love.svg" size={320} className="w-full" /></div>
          </div>
        </div>
      </section>
      <footer className="border-t-3 border-ink bg-ink text-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-6 px-5 py-8 sm:px-8">
          <Logo light />
          <p className="max-w-md text-base leading-relaxed">{t.foot}</p>
          <Languages lang={lang} label={t.nav.languages} dark />
        </div>
      </footer>
    </div>
  );
}

function Languages({ lang, label, dark }: { lang: Lang; label: string; dark?: boolean }) {
  return (
    <nav aria-label={label} className="flex">
      {LANGS.map((l) => (
        // "#top" keeps a family that is already set up on the page.
        <Link
          key={l}
          href={`${PATH[l]}#top`}
          lang={HTML_LANG[l]}
          hrefLang={HTML_LANG[l]}
          aria-current={l === lang ? "page" : undefined}
          className={cx("relative flex min-h-11 items-center px-2.5 text-base font-semibold", l === lang && "underline decoration-3 underline-offset-8", dark && "focus-visible:outline-white!")}
        >
          {l === "ar" ? LANG_NAME[l] : <><span className="sm:hidden" aria-hidden>{l.toUpperCase()}</span><span className="max-sm:sr-only">{LANG_NAME[l]}</span></>}
        </Link>
      ))}
    </nav>
  );
}

function Header({ lang, t }: { lang: Lang; t: Copy }) {
  return (
    <header className="relative z-10 mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-5 pt-5 sm:px-8">
      <Logo />
      <nav className="hidden items-center lg:flex">
        {t.nav.links.map(([href, label]) => (
          <a key={href} href={href} className="flex min-h-11 items-center px-3 text-base font-semibold hover:underline hover:decoration-3 hover:underline-offset-8">{label}</a>
        ))}
      </nav>
      <Languages lang={lang} label={t.nav.languages} />
    </header>
  );
}

function Hero({ lang, t }: { lang: Lang; t: Copy }) {
  return (
    <div className="relative mx-auto max-w-6xl px-5 pt-12 pb-72 sm:px-8 md:pt-20 md:pb-24 lg:min-h-[640px]">
      <div className="relative z-10 md:max-w-[58%]">
        <h1 className="land-in text-balance text-[2.5rem] font-bold leading-[1.3] md:text-6xl md:leading-[1.25]">{t.hero.title}</h1>
        <p className="land-in mt-5 max-w-lg text-xl leading-relaxed [--i:1]">{t.hero.text}</p>
        <div className="land-in mt-8 [--i:2]"><Sentence ids={["want", "drink", "water"]} label={t.hero.hear} lang={lang} /></div>
        <div className="land-in mt-8 flex flex-wrap gap-3 [--i:3]">
          <LinkBtn href={DEMO_VIDEO ? "#video" : "#board"} tone="sun" className="min-w-44">{DEMO_VIDEO ? t.hero.watch : t.hero.tryBoard}</LinkBtn>
          <Start label={t.hero.start} resume={t.hero.resume} tone="plain" className="min-w-36" />
        </div>
        <p className="land-in mt-4 text-base [--i:4]">{t.hero.note}</p>
      </div>
      {/* The fennec leans in from the edge of the screen. Drawn for the left edge, mirrored for the right one. */}
      <div aria-hidden data-peek="" data-early="" className="pointer-events-none absolute -bottom-10 end-[calc(min(0px,(72rem-100vw)/2)-70px)] w-80 md:bottom-4 md:w-[370px] lg:w-[540px]">
        <div className="land-side land-enter">
          <Pic src="/assets/mascots/fahm/hello.svg" className={cx("w-full", lang === "ar" ? "rotate-12" : "-rotate-12 -scale-x-100")} />
        </div>
      </div>
    </div>
  );
}

function Video({ title }: { title: string }) {
  const youtube = DEMO_VIDEO.match(/(?:youtu\.be\/|v=|embed\/|shorts\/)([\w-]{11})/)?.[1];
  const box = "aspect-video w-full rounded-3xl border-3 border-ink bg-ink";
  return (
    <div id="video" className="scroll-mt-4 lg:order-first lg:col-span-2">
      {youtube ? (
        <iframe src={`https://www.youtube-nocookie.com/embed/${youtube}?rel=0`} title={title} loading="lazy" allow="fullscreen; encrypted-media; picture-in-picture" className={box} />
      ) : (
        <video src={DEMO_VIDEO} aria-label={title} controls playsInline preload="metadata" className={box} />
      )}
    </div>
  );
}

/** The five places in the app, each on the colour it has there. Not buttons, so no shadow. */
function Doors({ items }: { items: Copy["does"]["items"] }) {
  const doors = [
    { id: "talk", pic: "hello", bg: "bg-teal", big: true },
    { id: "day", pic: "wake", bg: "bg-sun" },
    { id: "play", pic: "ball", bg: "bg-sky" },
    { id: "stories", pic: "book", bg: "bg-pink-soft" },
    { id: "photos", pic: "home", bg: "bg-lilac" },
  ] as const;
  return (
    <ul className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
      {doors.map((d, n) => {
        const big = "big" in d;
        return (
          <li key={d.id} {...rise(n)} className={cx("land-door flex flex-col rounded-3xl border-3 border-ink p-6", d.bg, big && "sm:col-span-2 lg:row-span-2 lg:p-10")}>
            <Pic src={pic(d.pic)} className={big ? "h-44 self-center lg:h-auto lg:min-h-0 lg:w-full lg:max-w-80 lg:flex-1" : "h-24 self-start"} />
            <h3 className={cx("mt-4 font-bold leading-normal", big ? "text-3xl" : "text-2xl")}>{items[d.id].title}</h3>
            <p className="mt-1 text-lg leading-relaxed">{items[d.id].text}</p>
          </li>
        );
      })}
    </ul>
  );
}

function Ai({ t }: { t: Copy["ai"] }) {
  return (
    <Band className="grid items-center gap-12 lg:grid-cols-2 lg:gap-16">
      <div>
        <H>{t.title}</H>
        <P className="mt-4 text-soft">{t.text}</P>
        <ol className="mt-8 flex flex-col gap-5">
          {t.steps.map((s, i) => (
            <li key={s.title} {...rise(i)} className="flex gap-4">
              <span aria-hidden className={cx("flex size-11 shrink-0 items-center justify-center rounded-full border-3 border-ink text-xl font-bold", i === 2 ? "bg-sun" : "bg-white")}>{i + 1}</span>
              <div>
                <h3 className="text-xl font-bold leading-normal">{s.title}</h3>
                <p className="text-lg leading-relaxed text-soft">{s.text}</p>
              </div>
            </li>
          ))}
        </ol>
        <P className="mt-8 rounded-2xl bg-sun-soft px-5 py-4">{t.limits}</P>
      </div>
      {/* A picture of the parent's review screen. */}
      <div aria-hidden data-play="" className="land-plan mx-auto w-full max-w-md rounded-[2rem] border-3 border-ink bg-white p-5 sm:p-7">
        <p className="land-step rounded-2xl border-3 border-ink bg-paper px-4 py-3 text-lg font-semibold leading-relaxed">{t.goal}</p>
        <div className="mt-5 grid grid-cols-3 gap-3">
          {["want", "drink", "water"].map((id, i) => {
            const w = word(id, "girl");
            return (
              <span key={id} style={{ "--i": i + 1 } as CSSProperties} className={cx("land-step flex flex-col items-center rounded-2xl p-2", TILE[w.cls])}>
                <Pic src={w.img} className="h-20 w-full" />
                <span lang="aeb" dir="rtl" className="text-lg font-bold leading-[1.7]">{w.text}</span>
              </span>
            );
          })}
        </div>
        <span className="land-step land-yes mt-6 flex min-h-14 [--i:5] items-center justify-center gap-2.5 rounded-2xl border-3 border-ink bg-teal px-4 text-center text-lg font-bold"><Icon name="check" />{t.approve}</span>
        <span className="land-step mt-3 flex min-h-14 [--i:6] items-center justify-center rounded-2xl border-3 border-ink px-4 text-center text-lg font-bold">{t.change}</span>
      </div>
    </Band>
  );
}
