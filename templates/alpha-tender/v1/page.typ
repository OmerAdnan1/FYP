// Alpha tender template: page layout for PDF. It replaces Quarto's own `page.typ` partial.
//
// Quorum's stamp filter sets the page background (the DRAFT watermark) before this file
// runs, so this file must never set `background`. `brand-color` comes from _brand.yml.
#set page(
  paper: "a4",
  margin: (x: 2.2cm, top: 3cm, bottom: 2.5cm),
  numbering: "1",
  header: [
    #set text(size: 9pt, fill: brand-color.primary)
    #grid(
      columns: (auto, 1fr),
      align: horizon,
      image("_template/logo.svg", height: 0.9cm, alt: "Alpha logo"),
      align(right)[*Alpha* · Tender response],
    )
    #v(-4pt)
    #line(length: 100%, stroke: 0.6pt + brand-color.primary)
  ],
  footer: context [
    #set text(size: 8pt, fill: luma(110))
    Alpha · Confidential
    #h(1fr)
    Page #counter(page).display("1 of 1", both: true)
  ],
)
#show heading: set text(fill: brand-color.primary)
