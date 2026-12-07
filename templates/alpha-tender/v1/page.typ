// Page design for alpha-tender@v1 (Alpha Ltd, a synthetic demo brand).
// Only page.typ is replaced; Quarto's other Typst partials stay as they are.
// The renderer passes quorum-status, quorum-version and quorum-commit, already checked
// against strict patterns. Any status other than "approved" gets the watermark.
#let alpha-navy = rgb("#1B365D")
#let alpha-teal = rgb("#148C8C")
#let alpha-amber = rgb("#E6A028")

#let quorum-approved = "$quorum-status$" == "approved"
#let quorum-version = "$quorum-version$"
#let quorum-commit = "$quorum-commit$"
#let quorum-fingerprint = (
  if quorum-version != "" { "Version " + quorum-version },
  if quorum-commit != "" { quorum-commit },
).filter(part => part != none).join(" · ", default: "")

// Gap and input boxes in Alpha colours (the quorum extension defines plain defaults first).
#let quorum-gap(body) = block(
  fill: rgb("#fde2e1"), stroke: (left: 3pt + rgb("#c92a2a")), inset: 8pt, width: 100%, body,
)
#let quorum-input(body) = box(
  fill: alpha-amber.lighten(70%), inset: (x: 3pt, y: 1pt), outset: (y: 2pt), text(weight: "bold", body),
)

#set page(
  paper: "a4",
  margin: (x: 2.3cm, top: 2.8cm, bottom: 2.5cm),
  header: [
    #grid(
      columns: (auto, 1fr),
      gutter: 6pt,
      align: horizon,
      image("_extensions/alpha-tender/logo.svg", height: 0.9cm),
      text(fill: alpha-navy, weight: "bold", size: 11pt)[Alpha Ltd],
    )
    #v(-4pt)
    #line(length: 100%, stroke: 1.5pt + alpha-teal)
  ],
  background: if not quorum-approved {
    // Small enough to fit across A4 on one line; never hyphenated.
    rotate(-40deg, text(size: 40pt, weight: "bold", fill: luma(88%), hyphenate: false)[DRAFT, NOT APPROVED])
  },
  footer: context [
    #set text(size: 8pt, fill: luma(40%))
    #quorum-fingerprint #h(1fr) Alpha Ltd #h(1fr) #counter(page).display("1")
  ],
)

#show heading: set text(fill: alpha-navy)
#show heading.where(level: 1): it => block(below: 0.8em)[#it #v(-0.6em) #line(length: 100%, stroke: 0.6pt + alpha-teal)]
#show link: set text(fill: alpha-teal)
