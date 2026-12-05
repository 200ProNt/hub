using System.IO;
using System.Windows;
using System.Windows.Media;
using System.Windows.Media.Effects;

namespace Hub
{
    public sealed class CaptionGlass : ShaderEffect
    {
        private static readonly DependencyProperty MaskProperty =
            RegisterPixelShaderSamplerProperty("Mask", typeof(CaptionGlass), 0);
        private static readonly DependencyProperty SceneProperty =
            RegisterPixelShaderSamplerProperty("Scene", typeof(CaptionGlass), 1, SamplingMode.Bilinear);

        public CaptionGlass(PixelShader shader, Visual scene, Rect bounds)
        {
            PixelShader = shader;
            SetValue(SceneProperty, new VisualBrush(scene) {
                AutoLayoutContent = false,
                ViewboxUnits = BrushMappingMode.Absolute,
                Viewbox = bounds,
                Stretch = Stretch.Fill
            });
            UpdateShaderValue(MaskProperty);
            UpdateShaderValue(SceneProperty);
        }

        public static PixelShader Load(string path)
        {
            var shader = new PixelShader { ShaderRenderMode = ShaderRenderMode.HardwareOnly };
            using (var stream = File.OpenRead(path))
                shader.SetStreamSource(stream);
            shader.Freeze();
            return shader;
        }

        public void SetBounds(Rect bounds)
        {
            var brush = (VisualBrush)GetValue(SceneProperty);
            if (brush.Viewbox != bounds)
                brush.Viewbox = bounds;
        }
    }
}
