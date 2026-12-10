-- Stamps every export with its state and fingerprint. Quorum's render step writes the
-- `quorum-render` metadata itself (never the document):
--
--   quorum-render:
--     watermark: "DRAFT, NOT APPROVED"   # "" for the approved version
--     status: "Draft"
--     version: "draft v2"
--     version-id: "<version UUID>"
--     sha: "<commit sha>"
--
-- With a watermark: a banner above the first section, and in PDF the watermark across
-- every page. Always: a first line with the version number and ID (on the title page),
-- and a last line with the version, its state and the commit SHA, so anyone holding the
-- file can tell exactly which version it is.

local function text_of(value)
  return value and pandoc.utils.stringify(value) or ""
end

local function banner(text)
  local content = pandoc.Inlines({ pandoc.Strong({ pandoc.Str(text) }) })
  if quarto.doc.is_format("typst") then
    return pandoc.Para(content)
  end
  return pandoc.Para({ pandoc.Span(content, { ["custom-style"] = "Quorum Flag" }) })
end

-- Typst markup for the watermark: one line per comma-separated part. The text comes from
-- Quorum's render step and is only capital letters, spaces and commas.
local function typst_watermark(watermark)
  local lines = watermark:gsub(",%s*", " \\ ")
  return '#set page(background: rotate(-40deg, align(center, text(54pt, weight: "bold", '
    .. "fill: luma(215))[" .. lines .. "])))"
end

function Pandoc(doc)
  local info = doc.meta["quorum-render"]
  if info == nil then
    return doc
  end
  local watermark = text_of(info.watermark)

  if watermark ~= "" and watermark:match("^[A-Z ,]+$") then
    if quarto.doc.is_format("typst") then
      quarto.doc.include_text("in-header", typst_watermark(watermark))
    end
    doc.blocks:insert(1, banner(watermark))
  end

  -- First on the title page: which version this is, by number and by ID.
  doc.blocks:insert(1, pandoc.Para(pandoc.Inlines(
    "Version " .. text_of(info.version) .. " · ID " .. text_of(info["version-id"])
  )))

  doc.blocks:insert(pandoc.HorizontalRule())
  doc.blocks:insert(pandoc.Para(pandoc.Inlines(
    "Version " .. text_of(info.version) .. " · " .. text_of(info.status)
      .. " · Commit " .. text_of(info.sha)
  )))
  return doc
end
