-- Quorum's shortcodes. The format check allows only these, plus Quarto's pagebreak.
--
--   {{< gap "what is missing" >}}   prints a highlighted MISSING box. A version with a gap
--                                    cannot be approved.
--   {{< input price_per_seat >}}    prints the value a person supplied in data/inputs.json,
--                                    with its source note as a footnote, or INPUT NEEDED.
--
-- Text from the document is only ever put into Pandoc elements (Str, Strong, Note), never
-- into raw Typst or Word XML, so a gap note cannot inject layout or code.

local INPUTS_FILE = "data/inputs.json"
local inputs = nil -- read once per render

local function read_inputs()
  if inputs ~= nil then
    return inputs
  end
  inputs = {}
  local file = io.open(INPUTS_FILE, "r")
  if file ~= nil then
    local text = file:read("a")
    file:close()
    local ok, decoded = pcall(quarto.json.decode, text)
    if ok and type(decoded) == "table" then
      inputs = decoded
    end
  end
  return inputs
end

-- A highlighted label. Word gets a named character style (the company template colours
-- it); Typst gets a highlight around Pandoc content, which the Typst writer escapes.
-- The words themselves say what it is, so it never relies on colour alone.
local function flag(label, detail)
  local content = pandoc.Inlines({ pandoc.Strong({ pandoc.Str(label) }) })
  if detail ~= nil and detail ~= "" then
    content:insert(pandoc.Space())
    content:extend(pandoc.Inlines(detail))
  end
  if quarto.doc.is_format("typst") then
    local highlighted = pandoc.Inlines({ pandoc.RawInline("typst", '#highlight(fill: rgb("#fde68a"))[') })
    highlighted:extend(content)
    highlighted:insert(pandoc.RawInline("typst", "]"))
    return highlighted
  end
  return pandoc.Inlines({ pandoc.Span(content, { ["custom-style"] = "Quorum Flag" }) })
end

local function gap(args, kwargs, meta, raw_args, context)
  local note = args[1] and pandoc.utils.stringify(args[1]) or ""
  if context == "text" then
    return "MISSING: " .. note
  end
  return flag("MISSING:", note)
end

local function input(args, kwargs, meta, raw_args, context)
  local key = args[1] and pandoc.utils.stringify(args[1]) or ""
  local entry = read_inputs()[key]
  local value = type(entry) == "table" and entry.value or nil
  -- JSON null, a missing key or an empty string all mean nobody supplied a value yet.
  if (type(value) ~= "string" and type(value) ~= "number") or value == "" then
    if context == "text" then
      return "INPUT NEEDED: " .. key
    end
    return flag("INPUT NEEDED:", key)
  end

  local text = tostring(value)
  if type(entry.unit) == "string" and entry.unit ~= "" then
    text = text .. " " .. entry.unit
  end
  if context == "text" then
    return text
  end
  local result = pandoc.Inlines(text)
  if type(entry.source_note) == "string" and entry.source_note ~= "" then
    result:insert(pandoc.Note({ pandoc.Para(pandoc.Inlines("Source: " .. entry.source_note)) }))
  end
  return result
end

return {
  ["gap"] = gap,
  ["input"] = input,
}
