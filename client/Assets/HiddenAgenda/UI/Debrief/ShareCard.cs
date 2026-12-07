using System.Collections.Generic;
using System.IO;
using HA.Core.Generated;
using UnityEngine;

namespace HiddenAgenda.UI
{
    public static class ShareCardExporter
    {
        private const int Width = 1200;
        private const int Height = 630;

        public static string Export(ShareCard card, string runId, long seed)
        {
            var image = new Texture2D(Width, Height, TextureFormat.RGB24, false);
            Fill(image, new Color32(7, 8, 10, 255));
            FillRect(image, 0, 0, Width, 22, new Color32(62, 88, 114, 255));
            FillRect(image, 54, 70, 14, Height - 140, new Color32(224, 160, 64, 255));
            DrawText(image, 95, 110, card.Headline, new Color32(127, 191, 142, 255), 4);
            var y = 230;
            foreach (var twist in card.Twists)
            {
                DrawText(image, 95, y, twist, new Color32(201, 214, 207, 255), 2);
                y += 54;
            }

            DrawText(
                image,
                95,
                Height - 70,
                $"EREBUS // SEED {seed} // " + runId.ToUpperInvariant(),
                new Color32(62, 88, 114, 255),
                2
            );
            image.Apply();
            var output = Path.Combine(
                Application.persistentDataPath,
                "sharecards",
                runId.Replace(':', '_') + ".png"
            );
            Directory.CreateDirectory(Path.GetDirectoryName(output)!);
            File.WriteAllBytes(output, image.EncodeToPNG());
            if (Application.isPlaying)
            {
                Object.Destroy(image);
            }
            else
            {
                Object.DestroyImmediate(image);
            }
            return output;
        }

        private static void Fill(Texture2D image, Color32 color)
        {
            var pixels = new Color32[Width * Height];
            for (var index = 0; index < pixels.Length; index++)
            {
                pixels[index] = color;
            }
            image.SetPixels32(pixels);
        }

        private static void FillRect(
            Texture2D image,
            int x,
            int y,
            int width,
            int height,
            Color32 color
        )
        {
            for (var py = Mathf.Max(0, y); py < Mathf.Min(Height, y + height); py++)
            {
                for (var px = Mathf.Max(0, x); px < Mathf.Min(Width, x + width); px++)
                {
                    image.SetPixel(px, Height - py - 1, color);
                }
            }
        }

        private static void DrawText(
            Texture2D image,
            int x,
            int y,
            string text,
            Color32 color,
            int scale
        )
        {
            var cursor = x;
            foreach (var character in text.ToUpperInvariant())
            {
                var glyph = Glyph(character);
                for (var row = 0; row < 7; row++)
                {
                    for (var column = 0; column < 5; column++)
                    {
                        if ((glyph[row] & (1 << (4 - column))) == 0)
                        {
                            continue;
                        }

                        FillRect(
                            image,
                            cursor + column * scale,
                            y + row * scale,
                            scale,
                            scale,
                            color
                        );
                    }
                }
                cursor += 6 * scale;
                if (cursor > Width - 30)
                {
                    break;
                }
            }
        }

        private static int[] Glyph(char character)
        {
            return character switch
            {
                'A' => new[] { 14, 17, 17, 31, 17, 17, 17 },
                'B' => new[] { 30, 17, 17, 30, 17, 17, 30 },
                'C' => new[] { 15, 16, 16, 16, 16, 16, 15 },
                'D' => new[] { 30, 17, 17, 17, 17, 17, 30 },
                'E' => new[] { 31, 16, 16, 30, 16, 16, 31 },
                'I' => new[] { 14, 4, 4, 4, 4, 4, 14 },
                'L' => new[] { 16, 16, 16, 16, 16, 16, 31 },
                'M' => new[] { 17, 27, 21, 21, 17, 17, 17 },
                'N' => new[] { 17, 25, 21, 19, 17, 17, 17 },
                'O' => new[] { 14, 17, 17, 17, 17, 17, 14 },
                'R' => new[] { 30, 17, 17, 30, 20, 18, 17 },
                'S' => new[] { 15, 16, 16, 14, 1, 1, 30 },
                'T' => new[] { 31, 4, 4, 4, 4, 4, 4 },
                'U' => new[] { 17, 17, 17, 17, 17, 17, 14 },
                _ => new[] { 0, 0, 0, 0, 0, 0, 0 }
            };
        }
    }
}
