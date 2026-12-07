// Page setup for starter@v1. Only page.typ is replaced; Quarto's other Typst partials
// stay as they are (replacing typst-show.typ breaks section numbering).
// The renderer passes quorum-status, quorum-version and quorum-commit, already checked
// against strict patterns. Any status other than "approved" gets the watermark.
#let quorum-approved = "$quorum-status$" == "approved"
#let quorum-version = "$quorum-version$"
#let quorum-commit = "$quorum-commit$"
#let quorum-fingerprint = (
  if quorum-version != "" { "Version " + quorum-version },
  if quorum-commit != "" { quorum-commit },
).filter(part => part != none).join(" · ", default: "")

#set page(
  paper: "a4",
  margin: (x: 2.5cm, y: 2.5cm),
  background: if not quorum-approved {
    // Small enough to fit across A4 on one line; never hyphenated.
    rotate(-40deg, text(size: 40pt, weight: "bold", fill: luma(88%), hyphenate: false)[DRAFT, NOT APPROVED])
  },
  footer: context [
    #set text(size: 8pt, fill: luma(40%))
    #quorum-fingerprint #h(1fr) #counter(page).display("1")
  ],
)
