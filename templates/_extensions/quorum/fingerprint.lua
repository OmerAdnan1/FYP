-- Word only: add "Version v2 · <commit sha>" as the last line, so an exported file can
-- be traced to the exact version it came from. The renderer passes quorum-version and
-- quorum-commit with -M after checking their format. Typst prints them in the footer.

local function value(meta, key)
  return meta[key] and pandoc.utils.stringify(meta[key]) or ""
end

function Pandoc(doc)
  if not quarto.doc.is_format("docx") then
    return nil
  end
  local parts = {}
  local version = value(doc.meta, "quorum-version")
  local commit = value(doc.meta, "quorum-commit")
  if version ~= "" then
    table.insert(parts, "Version " .. version)
  end
  if commit ~= "" then
    table.insert(parts, commit)
  end
  if #parts == 0 then
    return nil
  end
  local line = pandoc.Inlines(table.concat(parts, " · "))
  doc.blocks:insert(pandoc.Div({ pandoc.Para(line) }, { ["custom-style"] = "Quorum Fingerprint" }))
  return doc
end
