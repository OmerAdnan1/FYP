-- Default Typst functions for the gap and input boxes. A template may redefine them in
-- its page.typ partial, which Quarto places after the header includes.

local DEFINITIONS = [[
#let quorum-gap(body) = block(fill: rgb("#fde2e1"), stroke: (left: 3pt + rgb("#c92a2a")), inset: 8pt, width: 100%, body)
#let quorum-input(body) = box(fill: rgb("#fff3bf"), inset: (x: 3pt, y: 1pt), outset: (y: 2pt), text(weight: "bold", body))
]]

function Meta(meta)
  if not quarto.doc.is_format("typst") then
    return nil
  end
  local includes = meta["header-includes"]
  if includes == nil then
    includes = pandoc.MetaList({})
  elseif pandoc.utils.type(includes) ~= "List" then
    includes = pandoc.MetaList({ includes })
  end
  includes:insert(pandoc.MetaBlocks({ pandoc.RawBlock("typst", DEFINITIONS) }))
  meta["header-includes"] = includes
  return meta
end
