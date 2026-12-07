using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;
using HiddenAgenda.UI;

namespace HiddenAgenda.Editor
{
    public static class PortraitSheetImporter
    {
        private const string Root = "Assets/HiddenAgenda";
        private static readonly Dictionary<string, string> Sheets = new()
        {
            ["char:brandt"] = "brandt",
            ["char:hale"] = "hale",
            ["char:okafor"] = "okafor",
            ["char:quinlan"] = "quinlan",
            ["char:reyes"] = "reyes",
            ["char:vahl"] = "vahl"
        };

        private static readonly string[] SpriteNames =
        {
            "neutral",
            "smile",
            "frown",
            "fear",
            "anger",
            "shock",
            "corrupted"
        };

        public static void Import()
        {
            var setPath = Root + "/UI/Conversation/PortraitSet.asset";
            var portraits = AssetDatabase.LoadAssetAtPath<PortraitSet>(setPath);
            if (portraits == null)
            {
                portraits = ScriptableObject.CreateInstance<PortraitSet>();
                AssetDatabase.CreateAsset(portraits, setPath);
            }

            foreach (var sheet in Sheets)
            {
                var sprites = Load(sheet.Value);
                var complete = portraits.ConfigureActor(
                    sheet.Key,
                    sprites["neutral"],
                    sprites["smile"],
                    sprites["frown"],
                    sprites["fear"],
                    sprites["anger"],
                    sprites["shock"],
                    sprites["corrupted"]
                );
                if (!complete)
                {
                    throw new InvalidOperationException(
                        $"Portrait assets for '{sheet.Value}' are incomplete."
                    );
                }
            }

            EditorUtility.SetDirty(portraits);
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
        }

        private static Dictionary<string, Sprite> Load(string prefix)
        {
            var sprites = new Dictionary<string, Sprite>();
            foreach (var name in SpriteNames)
            {
                var path = $"{Root}/Art/Portraits/{prefix}_{name}.png";
                var importer = AssetImporter.GetAtPath(path) as TextureImporter;
                if (importer == null)
                {
                    continue;
                }
                importer.textureType = TextureImporterType.Sprite;
                importer.spriteImportMode = SpriteImportMode.Single;
                importer.filterMode = FilterMode.Point;
                importer.textureCompression = TextureImporterCompression.Uncompressed;
                importer.SaveAndReimport();
                var sprite = AssetDatabase.LoadAssetAtPath<Sprite>(path);
                if (sprite != null)
                {
                    sprites[name] = sprite;
                }
            }
            return sprites;
        }
    }
}
