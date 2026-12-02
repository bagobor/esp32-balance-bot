"""Off-screen shaded renders with VTK (no window is opened).

A scene is a list of (shape, family, offset) tuples; `family` picks the flat
colour.  Images are rendered at 2x and scaled down for clean edges.
"""
import vtk
from PIL import Image, ImageDraw, ImageFont
from vtk.util.numpy_support import vtk_to_numpy

# family -> (face colour, edge colour)
COLOURS = {
    "printed": ((0.96, 0.55, 0.13), (0.30, 0.15, 0.02)),   # accent: orange
    "tire": ((0.10, 0.10, 0.11), (0.42, 0.42, 0.44)),      # black
    "motor": ((0.27, 0.28, 0.30), (0.08, 0.08, 0.08)),     # dark grey
    "steel": ((0.78, 0.79, 0.81), (0.25, 0.25, 0.27)),     # shafts, screws, nuts
    "pcb": ((0.10, 0.52, 0.26), (0.03, 0.22, 0.10)),       # green
    "module": ((0.07, 0.36, 0.20), (0.02, 0.15, 0.08)),
    "driver": ((0.07, 0.36, 0.20), (0.02, 0.15, 0.08)),
    "socket": ((0.16, 0.16, 0.17), (0.02, 0.02, 0.02)),
    "battery": ((0.16, 0.42, 0.86), (0.05, 0.15, 0.38)),   # blue
    "strap": ((0.80, 0.16, 0.16), (0.35, 0.05, 0.05)),     # red velcro / rocker
    "black": ((0.14, 0.14, 0.15), (0.45, 0.45, 0.47)),
    "blue": ((0.13, 0.30, 0.62), (0.04, 0.10, 0.26)),      # small blue boards: IMU, 5 V converter
    "strip": ((0.93, 0.93, 0.90), (0.45, 0.45, 0.43)),     # LED strip tape
    "led": ((1.00, 1.00, 0.96), (0.50, 0.50, 0.46)),       # its LEDs
    "bed": ((0.90, 0.91, 0.93), (0.55, 0.56, 0.60)),       # build plate
    "gold": ((0.86, 0.70, 0.30), (0.45, 0.34, 0.10)),      # pins
    "terminal": ((0.20, 0.55, 0.32), (0.05, 0.22, 0.11)),  # screw terminal block
    "resistor": ((0.80, 0.66, 0.46), (0.38, 0.28, 0.16)),
    "ceramic": ((0.88, 0.72, 0.22), (0.42, 0.32, 0.06)),   # small capacitor
    "fuse": ((0.80, 0.62, 0.40), (0.40, 0.28, 0.14)),      # a 5 A blade fuse is tan
}

_cache = {}


def _polydata(shape):
    """(faces, edges) vtkPolyData for a CadQuery shape, tessellated once."""
    key = id(shape)
    if key not in _cache:
        pd = shape.toVtkPolyData(1e-3, 0.1)
        faces = vtk.vtkPolyData()
        faces.SetPoints(pd.GetPoints())
        faces.SetPolys(pd.GetPolys())
        edges = vtk.vtkPolyData()
        edges.SetPoints(pd.GetPoints())
        edges.SetLines(pd.GetLines())
        _cache[key] = (faces, edges, shape)     # keep the shape alive for id()
    return _cache[key][0], _cache[key][1]


def _moved(pd, offset):
    if not any(offset):
        return pd
    t = vtk.vtkTransform()
    t.Translate(*offset)
    f = vtk.vtkTransformPolyDataFilter()
    f.SetTransform(t)
    f.SetInputData(pd)
    f.Update()
    return f.GetOutput()


def _texture(image):
    """A PIL picture as a VTK texture."""
    import numpy as np
    from vtk.util.numpy_support import numpy_to_vtk

    pixels = np.ascontiguousarray(np.asarray(image.convert("RGB"))[::-1])      # VTK counts rows from the bottom
    h, w, _ = pixels.shape
    data = vtk.vtkImageData()
    data.SetDimensions(w, h, 1)
    data.GetPointData().SetScalars(numpy_to_vtk(pixels.reshape(-1, 3), deep=True))
    texture = vtk.vtkTexture()
    texture.SetInputData(data)
    texture.InterpolateOn()
    texture.MipmapOn()
    texture.RepeatOff()
    texture.EdgeClampOn()
    return texture


def _font(size):
    for name in ("/System/Library/Fonts/Helvetica.ttc", "/System/Library/Fonts/Supplemental/Arial.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def _fit(ren, cam, margin):
    """Dolly and pan the camera until the scene's bounding box fills the frame."""
    b = ren.ComputeVisiblePropBounds()
    corners = [(x, y, z) for x in b[0:2] for y in b[2:4] for z in b[4:6]]
    for _ in range(6):
        ren.ResetCameraClippingRange()
        pts = []
        for c in corners:
            ren.SetWorldPoint(*c, 1.0)
            ren.WorldToView()
            pts.append(ren.GetViewPoint())
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
        fp = cam.GetFocalPoint()
        ren.SetWorldPoint(*fp, 1.0)
        ren.WorldToView()
        ren.SetViewPoint(cx, cy, ren.GetViewPoint()[2])
        ren.ViewToWorld()
        w = ren.GetWorldPoint()
        shift = [w[i] / w[3] - fp[i] for i in range(3)]
        cam.SetFocalPoint(*(f + d for f, d in zip(fp, shift)))
        cam.SetPosition(*(q + d for q, d in zip(cam.GetPosition(), shift)))
        half = max(max(xs) - min(xs), max(ys) - min(ys)) / 2
        cam.Dolly((1 - margin) / half)
    ren.ResetCameraClippingRange()


def _balloon(draw, xy, text, font, r=21):
    x, y = xy
    draw.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255), outline=(40, 40, 40), width=3)
    draw.text((x, y), text, font=font, fill=(20, 20, 20), anchor="mm")


def render(scene, path, direction, size=(1600, 1200), zoom=1.0, labels=(), legend=(), caption=None,
           supersample=2, view_angle=14.0, margin=0.06, textures=None):
    """Render `scene` to a PNG.

    direction : vector from the scene centre towards the camera (Z is up)
    zoom      : 1.0 = the scene's bounding box just fits the frame
    labels    : [(text, (x, y, z) anchor, (dx, dy) pixel offset)]; a text made
                of digits is drawn as a numbered balloon
    legend    : [(number, text)] printed in a strip added below the picture
    caption   : one line of text in the bottom-left corner
    textures  : {family: (PIL picture, (x0, x1, y0, y1))}: the picture is laid
                over that family from above, its corners at these X and Y
    """
    vtk.vtkMapper.SetResolveCoincidentTopologyToPolygonOffset()
    ren = vtk.vtkRenderer()
    ren.SetBackground(1, 1, 1)

    by_family = {}
    for shape, family, offset in scene:
        faces, edges = _polydata(shape)
        fa, ea = by_family.setdefault(family, (vtk.vtkAppendPolyData(), vtk.vtkAppendPolyData()))
        fa.AddInputData(_moved(faces, offset))
        ea.AddInputData(_moved(edges, offset))

    for family, (fa, ea) in by_family.items():
        face_rgb, edge_rgb = COLOURS[family]
        normals = vtk.vtkPolyDataNormals()
        normals.SetInputConnection(fa.GetOutputPort())
        normals.SetFeatureAngle(35)
        normals.SplittingOn()
        fm = vtk.vtkPolyDataMapper()
        fm.SetInputConnection(normals.GetOutputPort())
        fm.ScalarVisibilityOff()
        actor = vtk.vtkActor()
        actor.SetMapper(fm)
        p = actor.GetProperty()
        p.SetColor(*face_rgb)
        p.SetAmbient(0.38)
        p.SetDiffuse(0.66)
        p.SetSpecular(0.08)
        p.SetSpecularPower(20)
        if textures and family in textures:
            image, (x0, x1, y0, y1) = textures[family]
            flat = vtk.vtkTextureMapToPlane()
            flat.SetInputConnection(normals.GetOutputPort())
            flat.AutomaticPlaneGenerationOff()
            flat.SetOrigin(x0, y0, 0)
            flat.SetPoint1(x1, y0, 0)
            flat.SetPoint2(x0, y1, 0)
            fm.SetInputConnection(flat.GetOutputPort())
            actor.SetTexture(_texture(image))
            p.SetColor(1, 1, 1)
        ren.AddActor(actor)

        em = vtk.vtkPolyDataMapper()
        em.SetInputConnection(ea.GetOutputPort())
        em.ScalarVisibilityOff()
        edge_actor = vtk.vtkActor()
        edge_actor.SetMapper(em)
        ep = edge_actor.GetProperty()
        ep.SetColor(*edge_rgb)
        ep.SetLineWidth(1.1 * supersample)
        ep.LightingOff()
        ren.AddActor(edge_actor)

    kit = vtk.vtkLightKit()
    kit.SetKeyLightIntensity(0.85)
    kit.SetKeyLightWarmth(0.5)
    kit.SetFillLightWarmth(0.5)
    kit.SetBackLightWarmth(0.5)
    kit.SetHeadLightWarmth(0.5)
    kit.SetKeyToFillRatio(2.2)
    kit.SetKeyToHeadRatio(3.0)
    kit.AddLightsToRenderer(ren)

    win = vtk.vtkRenderWindow()
    win.SetOffScreenRendering(1)
    win.SetMultiSamples(0)
    win.AddRenderer(ren)
    win.SetSize(size[0] * supersample, size[1] * supersample)

    b = ren.ComputeVisiblePropBounds()
    centre = [(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2]
    cam = ren.GetActiveCamera()
    cam.SetViewAngle(view_angle)
    cam.SetFocalPoint(*centre)
    cam.SetPosition(*(c + d for c, d in zip(centre, direction)))
    cam.SetViewUp(0, 0, 1)
    ren.ResetCamera()
    _fit(ren, cam, margin)
    if zoom != 1.0:
        cam.Dolly(zoom)
        ren.ResetCameraClippingRange()

    ren.SetUseSSAO(True)                 # soft contact shading in the corners
    ren.SetSSAORadius(12.0)
    ren.SetSSAOBias(0.5)
    ren.SetSSAOKernelSize(128)
    ren.SetSSAOBlur(True)

    win.Render()
    grab = vtk.vtkWindowToImageFilter()
    grab.SetInput(win)
    grab.SetInputBufferTypeToRGB()
    grab.ReadFrontBufferOff()
    grab.Update()
    img_data = grab.GetOutput()
    w, h, _ = img_data.GetDimensions()
    pixels = vtk_to_numpy(img_data.GetPointData().GetScalars()).reshape(h, w, -1)[::-1]
    img = Image.fromarray(pixels[:, :, :3].copy(), "RGB").resize(size, Image.LANCZOS)

    draw = ImageDraw.Draw(img)
    font = _font(26)
    for text, anchor, (dx, dy) in labels:
        ren.SetWorldPoint(anchor[0], anchor[1], anchor[2], 1.0)
        ren.WorldToDisplay()
        px, py, _ = ren.GetDisplayPoint()
        ax, ay = px / supersample, size[1] - py / supersample
        tx, ty = ax + dx, ay + dy
        if dx or dy:
            draw.line([(ax, ay), (tx, ty)], fill=(40, 40, 40), width=2)
            draw.ellipse([ax - 4, ay - 4, ax + 4, ay + 4], fill=(40, 40, 40))
        if text.isdigit():
            _balloon(draw, (tx, ty), text, font)
        else:
            l, t, r, btm = draw.textbbox((tx, ty), text, font=font, anchor="mm")
            draw.rounded_rectangle([l - 8, t - 5, r + 8, btm + 5], radius=6, fill=(255, 255, 255),
                                   outline=(40, 40, 40), width=2)
            draw.text((tx, ty), text, font=font, fill=(20, 20, 20), anchor="mm")
    if caption:
        draw.text((28, size[1] - 26), caption, font=_font(24), fill=(70, 70, 70), anchor="lm")

    if legend:
        cols, row_h, pad = 3, 54, 30
        rows = -(-len(legend) // cols)
        strip = Image.new("RGB", (size[0], size[1] + rows * row_h + pad), (255, 255, 255))
        strip.paste(img, (0, 0))
        draw = ImageDraw.Draw(strip)
        col_w = (size[0] - 2 * pad) / cols
        for k, (number, text) in enumerate(legend):
            x = pad + (k // rows) * col_w + 24
            y = size[1] + (k % rows) * row_h + row_h / 2
            _balloon(draw, (x, y), str(number), font)
            draw.text((x + 36, y), text, font=font, fill=(20, 20, 20), anchor="lm")
        img = strip

    img.save(path, optimize=True)
    win.Finalize()
    return path
