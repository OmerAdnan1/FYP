-- Sections write pictures as ../assets/<name> (relative to the section file, which suits
-- the editor). Quarto inlines every section into document.qmd, so at render time the
-- path must be relative to document.qmd instead.

function Image(image)
  if image.src:sub(1, #"../assets/") == "../assets/" then
    image.src = image.src:sub(#"../" + 1)
  end
  return image
end
