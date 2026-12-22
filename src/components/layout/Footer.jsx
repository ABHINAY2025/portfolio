import React from 'react';
import { Container, ArrowUpRight } from '../ui/site.jsx';
import { defaultContent, GAME_URL } from '../../data/content.jsx';
import FooterScene from './FooterScene.jsx';

/* Closing section: a white card with the links, tucked behind a Blender-rendered
   landscape whose hills overlap the card's lower edge. */

const SCENE_W = 'max(100vw, 900px, 120svh)'; // tall and narrow screens see the middle, around the road

export default function Footer({ onNavigate = () => {}, links = [], contact = defaultContent.contact }) {
  const socials = [
    ['GitHub', contact.github],
    ['LinkedIn', contact.linkedin],
    ['Email', `mailto:${contact.email}`],
    ['Résumé', contact.resumeUrl],
    ['Arcade', GAME_URL],
  ].filter(([, h]) => h);

  return (
    <footer className="site relative isolate flex min-h-[100svh] flex-col overflow-hidden bg-paper text-carbon" style={{ '--sw': SCENE_W }}>
      <Container max="max-w-[1180px]" className="flex shrink-0 grow flex-col pt-[clamp(16px,3.4vh,36px)]">
        {/* the bottom padding is the part of the card that the hills cover */}
        <div className="flex-1 rounded-t-[28px] bg-white px-[clamp(22px,3.4vw,48px)] pb-[calc(var(--sw)*0.085)] pt-[clamp(22px,2.4vw,36px)] shadow-[0_30px_80px_-50px_rgba(120,50,10,0.45)]">
          <div className="grid grid-cols-[1.5fr_1fr_1fr] gap-10 max-lg:grid-cols-2 max-sm:gap-x-6 max-sm:gap-y-8">
            <div className="max-lg:col-span-2">
              <h2 className="font-wide text-[clamp(28px,2.6vw,38px)] font-extrabold uppercase leading-[0.95] tracking-[-0.03em]">
                Let&rsquo;s build<br />what&rsquo;s next.
              </h2>
              <a
                href={`mailto:${contact.email}`}
                className="group mt-4 inline-flex max-w-full items-center gap-2 border-b border-carbon/25 pb-1 text-[clamp(15px,1.3vw,18px)] transition-colors hover:border-carbon"
              >
                <span className="min-w-0 break-all">{contact.email}</span>
                <ArrowUpRight className="h-4 w-4 shrink-0 transition-transform group-hover:rotate-45" />
              </a>
            </div>
            <nav aria-label="Footer">
              <p className="mb-3.5 text-[14px] font-semibold">Sitemap</p>
              <ul className="grid grid-cols-2 gap-x-6 gap-y-2 max-sm:grid-cols-1">
                {links.map(([id, label]) => (
                  <li key={id}>
                    <button type="button" onClick={() => onNavigate(id)} className="text-[14.5px] text-smoke transition-colors hover:text-carbon">
                      {label}
                    </button>
                  </li>
                ))}
              </ul>
            </nav>
            <div>
              <p className="mb-3.5 text-[14px] font-semibold">Elsewhere</p>
              <ul className="grid grid-cols-2 gap-x-6 gap-y-2 max-sm:grid-cols-1">
                {socials.map(([label, href]) => (
                  <li key={label}>
                    <a href={href} target="_blank" rel="noopener noreferrer" className="group inline-flex items-center gap-1 text-[14.5px] text-smoke transition-colors hover:text-carbon">
                      {label}
                      <ArrowUpRight className="h-3 w-3 opacity-0 transition-opacity group-hover:opacity-100" />
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          </div>
          <div className="mt-6 flex flex-wrap items-center justify-between gap-x-6 gap-y-2 border-t border-carbon/10 pt-4 text-[13px] text-smoke">
            <span>© {new Date().getFullYear()} Abhinay Marripelli · Hyderabad, India</span>
            <button type="button" onClick={() => onNavigate('top')} className="inline-flex items-center gap-1.5 transition-colors hover:text-carbon">
              Back to top <ArrowUpRight className="h-3 w-3 -rotate-45" />
            </button>
          </div>
        </div>
      </Container>

      {/* takes whatever height the card leaves, so both fit on one screen; short
          screens crop the foreground, and the card absorbs any extra height */}
      <div
        className="relative z-10 shrink-0 grow-[9999]"
        style={{ flexBasis: 'calc(var(--sw) * 0.27)', maxHeight: 'calc(var(--sw) * 5 / 12)', marginTop: 'calc(var(--sw) * -0.127)' }}
      >
        <FooterScene className="absolute left-1/2 top-0 -translate-x-1/2" style={{ width: 'var(--sw)' }} />
      </div>
    </footer>
  );
}
