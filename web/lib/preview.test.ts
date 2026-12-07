import { describe, expect, it } from "vitest";

import { createPreview } from "./preview";

const render = createPreview({
  inputs: {
    price_per_seat: { value: "1200", unit: "PKR" },
    empty_value: { value: null },
  },
  assetUrl: (name) => `https://api.test/assets/${name}`,
});

describe("preview", () => {
  it("renders Markdown and hides Pandoc attributes", () => {
    const html = render("## Timeline {#sec-timeline}\n\nSix **weeks**.");

    expect(html).toContain("<h2>Timeline </h2>");
    expect(html).toContain("<strong>weeks</strong>");
    expect(html).not.toContain("sec-timeline");
  });

  it("shows gaps, inputs and page breaks", () => {
    const html = render(
      '{{< gap "ISO <certificate> missing" >}} {{< input price_per_seat >}} ' +
        "{{< input empty_value >}} {{< input unknown >}} {{< pagebreak >}}",
    );

    expect(html).toContain("MISSING: ISO &lt;certificate&gt; missing");
    expect(html).toContain('<span class="quorum-input">1200 PKR</span>');
    expect(html).toContain("INPUT NEEDED: empty_value");
    expect(html).toContain("INPUT NEEDED: unknown");
    expect(html).toContain("page break");
  });

  it("loads pictures only from the document's assets", () => {
    const own = render(
      "![Plan](assets/img-0123456789abcdef.png){#fig-plan width=80%}",
    );
    const outside = render("![x](https://tracker.example/pixel.png)");

    expect(own).toContain(
      'src="https://api.test/assets/img-0123456789abcdef.png"',
    );
    expect(own).not.toContain("width=80%");
    expect(outside).not.toContain("tracker.example");
    expect(outside).toContain("Picture not shown");
  });

  it("shows raw HTML as text", () => {
    const html = render("<script>alert(1)</script>");

    expect(html).not.toContain("<script>");
    expect(html).toContain("&lt;script&gt;");
  });
});
