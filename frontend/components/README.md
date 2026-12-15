# Base components

Built in step 2 from the Version 5 section of Figma file
`DvDt3nT6sayJ6hk3dMlhw7`, read through the Figma MCP server.

See them all at `/components` on the dev server. That page is a sheet to
compare against Figma, not one of the six screens.

| Component | Figma source | Note |
| --- | --- | --- |
| `Button` | component `V5 / Button`, node 450:207 | 3 kinds, 4 states |
| `FilterChip`, `StatusTag` | component `V5 / Chip`, node 450:224 | one Figma component, two components here |
| `Tab` | component `V5 / Tab`, node 450:231 | 3 states |
| `NavItem` | component `V5 / Nav item`, node 450:241 | 3 states |
| `Card` | frames 452:195, 453:283, 453:296 | not a Figma component |
| `Callout` | frame 452:199 on the welcome card | not a Figma component |
| `StepList` | frame 453:296 on the processing screen | not a Figma component |

## Rules these follow

- No colour, radius, border width, type size or spacing is written in a
  component. Every one of them is a token in `styles/tokens.css`.
- Hover, pressed and disabled are CSS states, not props. Figma has to draw
  them as separate variants because Figma cannot hover. A browser can.
- Yellow is a fill behind dark text only, never text and never a thin line.
  White text appears only on `--color-primary-strong`, never on the orange
  or the yellow, because it fails contrast on both.

## Where this differs from Figma, and why

1. **Button radius.** The Figma component master gives primary a 12px radius
   and the others 8px. Every button actually placed on a Version 5 screen
   uses the 6px control radius, and that is what the rendered frames show.
   The screens are what we are building, so 6px wins.
2. **Button outline width.** The Figma component description says 2px. The
   geometry in the same component says 1px, and so does the render. 1px wins.
   The descriptions on `V5 / Tab` and `V5 / Nav item` are stale in the same
   way, and are ignored for the same reason.
3. **Status tag states.** Figma draws the status chip with four states,
   including hover and selected. A status tag is a label and cannot be
   clicked, so those states can never happen. Two are kept: the normal tag,
   and a quieter `muted` one for a row with nothing behind it.
4. **Step list padding.** Figma uses 18px top and bottom inside the steps
   panel. The card uses 20px. Two pixels, inside the drift we allow.
5. **Icon tiles are empty.** Version 5 draws the square in a nav item as an
   empty placeholder. There is no icon set in the file. Still to ask about.

## `demoState`

`Button`, `FilterChip`, `Tab` and `NavItem` take an optional `demoState` of
`"hover"` or `"pressed"`. It forces the look of that state so the sheet at
`/components` can show every state in one screenshot and be lined up against
the Figma component frames. No screen passes it.

## Added after step 2

| Component | Step | Figma source | Note |
| --- | --- | --- | --- |
| `ButtonLink` | 4 | same as `Button` | looks identical, renders a link |
| `AppShell` | 3 | the frame every screen shares | skip link, sidebar, main |
| `Sidebar` | 3 | frames 452:210, 453:264 | the only client component |
| `PageHeader` | 3 | frames 452:225, 453:277 | title, subtitle, optional action |
| `nav.ts` | 3 | the three sidebar rows | navigation as data, not markup |

**Button or ButtonLink?** If activating it changes the page, it is a link.
If it does something on the page, it is a button. Version 5's welcome
actions all change the page, so all three are links.

## Added in step 5

| Component | Figma source | Note |
| --- | --- | --- |
| `TwoColumns` | frames 452:229, 452:282, 453:281 | left flexible, right 330px fixed |
| `Dropzone` | component `V5 / Dropzone`, node 451:198 | one hidden file input, two labels |
| `Callout tone="plain"` | frame 452:239 | the white note, smaller than the yellow one |
| `StepList tone="preview"` | frame 452:243 | yellow numbers, no current step |

**Why the right column is fixed and the left is not.** Figma builds it that
way: Left is `flex 1 0 0` and Right is a fixed 330. So the page holds its
shape on any desktop width with no breakpoint, because the side panel is
written to a measure and the main column takes what is left.

**The processing frame uses 320 for the right column, not 330.** Two of the
three two column frames use 330, so that is the token. Revisit at step 7.

## Added in step 7

| Component | Figma source | Note |
| --- | --- | --- |
| `FileList` | frame 453:220 on the import screen | the files added card |
| `ProgressBar` | frame 453:286 on the processing screen | the only inline style in the app |
| `Dropzone onFiles` | component `V5 / Dropzone`, node 451:198 | drag and drop, and the drag over state 451:190 |
| `Button aria-disabled` | the four button states in Figma | unavailable, but still reachable |

**The right column stays at 330, and the processing frame is the odd one
out.** Step 5 left this open. Having now built both frames, the split is
clean: the two saved games frames use a 330 right column and a 22 by 15
page header, the import and processing frames use 320 and 20 by 14. It reads
as two drafting sessions rather than a decision. One number has to win on a
real screen, because the sidebar is shared, so 330 and 22 by 15 win and the
import and processing columns are 10px narrower than their frames. Nothing
else moves.

**aria-disabled, not disabled.** A `disabled` button is taken out of the tab
order. Somebody moving through the page by keyboard never reaches it, never
hears it and never finds out why it cannot be pressed. `aria-disabled` keeps
it reachable, has it announced as unavailable, and the screen puts the
reason in text beside it. `Button` swallows the click centrally, so no
screen has to remember. Both look the same, because the CSS targets both.

**The dropzone's button is optional now.** The saved games frame puts a
Choose files button under the box, node 452:235. The import frame, node
453:216, is the dashed box on its own. So `chooseLabel` and `dragHint` are
optional and the import screen leaves them out. This costs a keyboard user
nothing: the box is a label for the file input, and the input is what takes
focus, so the control is reachable either way.

**The progress bar's colours fail a contrast rule, and are left alone.** The
orange fill against the grey track measures about 1.1 to 1. WCAG 1.4.11 asks
3 to 1 of a graphic you have to read. The colours are Figma's and are not
changed here. Instead the same progress is written in words directly above
the bar, so nothing is lost if the bar cannot be made out, and the bar
carries `role="progressbar"` with a real `aria-valuenow`. This is written
down rather than quietly fixed, because the palette is the designer's call.

## Added in step 8

| Component | Figma source | Note |
| --- | --- | --- |
| `MetricSlot` | component `V5 / Metric slot`, node 451:221 | label, number, source line, accent bar |
| `ResultCard` | frames 455:259, 455:326, 455:360, 482:349 | the same card shape four times over |
| `TabList` | frame 455:249 on the results screen | the full tab pattern, arrow keys and all |
| `SessionChart` | frame 455:263 on the results screen | one bar per game, read against a target line |
| `Callout tone="warning"` | frame 455:346 | plain geometry, yellow accent |
| `FilterChip aria-disabled` | the results variant toggle | drawn, reachable, announced unavailable |

**A tab is not a button that looks selected.** `TabList` carries the three
parts the pattern needs: `role="tab"` with `aria-selected` and
`aria-controls`; a roving tabindex, so Tab moves through the row once rather
than five times; and the arrow keys, Home and End to move inside it. Moving
with an arrow also selects, because nothing is fetched when a view changes,
so there is no reason to make somebody press Enter as well.

**The chart's colours were measured, not judged by eye.** The orange and the
yellow were run through a colour vision validator against white: deutan 15.9
and tritan 23.1 against a target of 8, so the two fills are easy to tell
apart; normal vision 21.8. What they are not is strong enough against white
on their own, at 2.92 to 1 and 1.54 to 1. That is why every bar keeps the
1px outline Figma gives it, which measures 4.88 to 1 and 4.98 to 1, so the
shape of a bar is carried by its edge. The same numbers are written out in a
table that is never drawn and is read out in full by a screen reader, and
every bar is a button whose name already carries its values.

**A bar's height cannot be a placeholder.** "XX min" works as text; a bar of
no particular height does not. With every number still null the chart draws
its axes, gridlines and XX ticks and says in words why there are no bars.
The component sheet is where the chart is exercised with invented minutes,
and that card says so on its face, because a picture travels into a slide
without its caption.

**The target line is drawn over the bars.** Figma lists it before them,
which puts a bar on top, and that is harmless in a drawing where no bar
reaches it. With real numbers the one game that runs long would hide the
line and its label behind its own bar, which is the case the line exists
for. A threshold line belongs over the data it judges.

**Two radius corrections, found by measuring the real tabs and chips.**
`Tab` was built in step 2 at the 8px card radius. Four of the five tabs on
the results frame are 6px and only Outcome is 8, so the tab takes the 6px
control radius. The filter chip was built at the 12px surface radius and the
real chips on node 461:312 are 6px, so it takes the control radius too.

## Added in step 9

| Component | Figma source | Note |
| --- | --- | --- |
| `GameRow` | frame 452:284 on the home with game screen | one game as an `<li>` |
| `MetricSlot framed={false}` | instance 452:306 in the side panel | the same slot without its own box |
| `StatusTag` radius | instances 452:289 and 452:298 | 6px, not 4px |

**The status tag radius was wrong, and it is the third one of these.** Step 2
built it from the component master at 4px. Every status tag really placed on
a Version 5 screen is drawn at the 6px control radius, the same way the
button, the tab and the filter chip were. Four components built from a
master, four corrections found by measuring the screens instead. The rule
that keeps falling out of this: **the frames are the design, the component
masters are a sketch of it.**

**One slot, two homes.** On the results screen the three metric slots sit
straight on the page and each draws its own box. In the saved games side
panel they sit inside a card that already has a border, so `framed={false}`
drops theirs and moves the accent bar flush to the left edge, which is what
Figma does too. The alternative was a second near identical component, which
would then need the same fix twice every time one is found.

**A row with a long name does not push the button off the end.** The labels
column is `flex: 1 0 0` with `min-width: 0`, which is the one line that lets
a flex item shrink below the width of its own text. Without it a long game
name would widen the row until the status tag and Open slid out of view.

**Why "Open" carries a hidden game name.** Two links both reading "Open" are
two identical links to anybody who cannot see which row they are in, and a
screen reader's list of links would be nothing but the word Open repeated.
The visible word stays as Figma draws it and the game name rides along as
text that is never drawn. Same technique as the Remove buttons in `FileList`.
