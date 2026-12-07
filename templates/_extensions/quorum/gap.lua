-- {{< gap "what is missing" >}}: a highlighted "MISSING: ..." box.
-- The text is document data: it is only ever emitted as Pandoc text (Str and Space),
-- which every writer escapes, never as raw Word or Typst code.

local function message(args)
  local text = args[1] and pandoc.utils.stringify(args[1]) or ""
  if text == "" then
    text = "no description given"
  end
  return pandoc.Inlines("MISSING: " .. text)
end

local function as_block(text)
  if quarto.doc.is_format("docx") then
    return pandoc.Div({ pandoc.Para(text) }, { ["custom-style"] = "Quorum Gap" })
  elseif quarto.doc.is_format("typst") then
    return pandoc.Blocks({
      pandoc.RawBlock("typst", "#quorum-gap["),
      pandoc.Para(text),
      pandoc.RawBlock("typst", "]"),
    })
  end
  return pandoc.Para(pandoc.Strong(text))
end

local function as_inline(text)
  if quarto.doc.is_format("docx") then
    return pandoc.Span(text, { ["custom-style"] = "Quorum Input Needed" })
  elseif quarto.doc.is_format("typst") then
    local inlines = pandoc.Inlines({ pandoc.RawInline("typst", "#quorum-input[") })
    inlines:extend(text)
    inlines:insert(pandoc.RawInline("typst", "]"))
    return inlines
  end
  return pandoc.Strong(text)
end

return {
  ["gap"] = function(args, kwargs, meta, raw_args, context)
    local text = message(args)
    if context == "block" then
      return as_block(text)
    end
    return as_inline(text)
  end,
}
