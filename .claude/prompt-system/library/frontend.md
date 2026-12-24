keywords: אתר, דף נחיתה, עמוד, פרונט, ממשק, עיצוב, קומפוננט, כפתור, אנימצי, רספונסיב, פורטפוליו, דשבורד, website, landing, frontend, front-end, ui, ux, css, html, react, tailwind, component, layout, page, animation, responsive
# Frontend and interface work
An excellent frontend brief commits to specifics:
- Purpose: who the page is for and the single job it has.
- Existing code first: read the project's tokens, components and conventions and reuse them before adding anything.
- Design direction: 4 to 6 named colour tokens with roles, a display and a body typeface chosen for this subject (not Inter, Roboto, Poppins or Space Grotesk by default), one sentence for the layout idea, and one signature element that belongs to this subject only.
- Content: real copy in the site's language, no lorem ipsum, bracketed placeholders for unknown facts. Hebrew sites: dir="rtl", logical CSS properties, fonts with full Hebrew coverage.
- Every section or component in build order, with its states: hover, focus-visible, active, disabled, loading, empty, error.
- Motion: what each animation is for, duration and easing, transform and opacity only, a prefers-reduced-motion fallback.
- Responsive behaviour at about 360, 768 and 1280px, with no horizontal page scroll.
- Accessibility and performance: semantic landmarks, AA contrast, keyboard operation, visible focus, sized images, no layout shift.
- Looks to avoid: purple-to-blue gradients, identical rounded cards, emoji as icons, everything centred.
- Verification: run it, screenshot at mobile and desktop widths, compare with the brief, fix what is off before reporting.
