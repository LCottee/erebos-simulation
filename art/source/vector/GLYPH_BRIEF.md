    # HTAS glyph: brief for the final drawing
    
    `glyph_htas.svg` is a starter built from straight lines. Redraw it in Inkscape and replace it.
    
    ## What it is
    The emblem of Halvorsen-Tieu Applied Sciences, Polar Division. It is stencilled on walls, doors and floors, so it must survive being painted with stencils and rendered at 480p.
    
    ## Requirements
    - One colour, institutional blue `#3E5872` (palette `institutional_blue_4`). It must also work as a single-colour stencil.
    - It reads as a **faceless head** (a faceted head shape with no face, or a recessed opening) over a point or shoulders shape. This is the uncanny hook in `STYLE_GUIDE.md`, so keep it, but keep it subtle: first impression is a corporate badge.
    - Straight lines and angles only, on a 16-unit grid, no curves. It should look like it could be cut from a low-poly model.
    - Must read at 16×16 pixels (an icon) and at 3 m wide (a floor marking).
    - Stencil-style bridges (small gaps) are welcome where a real stencil would need them.
    - The line **HTAS POLAR DIVISION** sits below. Use a stencil font (OFL or commercial; candidates in `../../TECHNICAL_SPEC.md`), and convert the text to outlines before export.
    
    ## Files to deliver
    - `glyph_htas.svg`: the master, with the text as outlines.
    - `glyph_htas_mark.svg`: the mark only, without text.
    - Exports, all in blue on transparent: `glyph_htas_16.png`, `_32.png`, `_64.png`, `_256.png`, `_1024.png`.
    - Put the final PNGs in `client/Assets/HiddenAgenda/Art/Textures/` as `tex_glyph_htas_*.png`.
    
    ## Checks
    - Fill the shape with each palette colour it will appear in (blue on concrete, blue on cream, blue on teal) and confirm it reads.
    - View it at 16 px and at 64 px.
    - Confirm it still reads as a head and not as a face with features.
    
