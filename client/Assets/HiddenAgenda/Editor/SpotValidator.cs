using System;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;
using HiddenAgenda.Presentation;
using UnityEditor;
using UnityEngine;

namespace HiddenAgenda.Editor
{
    public static class SpotValidator
    {
        [MenuItem("HA/Validate Feed Spots")]
        public static void Validate()
        {
            var contentPath = Path.GetFullPath(
                Path.Combine(Application.dataPath, "../../content/scenarios/erebus/locations.yaml")
            );
            var content = File.ReadAllText(contentPath);
            var expected = ParseLocations(content);
            var allowedHotspots = ParseHotspotIds(content);
            var problems = new List<string>();
            foreach (var stage in Resources.FindObjectsOfTypeAll<FeedStage>())
            {
                if (!EditorUtility.IsPersistent(stage))
                {
                    Compare(stage, expected, problems);
                }
            }
            foreach (var hotspot in Resources.FindObjectsOfTypeAll<Hotspot>())
            {
                if (EditorUtility.IsPersistent(hotspot))
                {
                    continue;
                }

                if (!allowedHotspots.Contains(hotspot.TargetId))
                {
                    problems.Add($"Hotspot target is not in locations.yaml: {hotspot.TargetId}");
                }
            }

            if (problems.Count == 0)
            {
                Debug.Log("Feed spot validation passed with zero problems.");
                return;
            }

            Debug.LogError($"Feed spot validation found {problems.Count} problems:\n" +
                           string.Join("\n", problems));
        }

        private static Dictionary<string, HashSet<string>> ParseLocations(string yaml)
        {
            var result = new Dictionary<string, HashSet<string>>();
            var location = Regex.Match(
                yaml,
                @"\{ id: (loc:[^,]+).*?spots: \[(.*?)\] \}",
                RegexOptions.Singleline
            );
            while (location.Success)
            {
                var spots = new HashSet<string>(StringComparer.Ordinal);
                foreach (Match spot in Regex.Matches(location.Groups[2].Value, @"spot:[\w.]+"))
                {
                    spots.Add(spot.Value);
                }

                result[location.Groups[1].Value] = spots;
                location = location.NextMatch();
            }

            return result;
        }

        private static void Compare(
            FeedStage stage,
            Dictionary<string, HashSet<string>> expected,
            List<string> problems
        )
        {
            if (!expected.TryGetValue(stage.LocationId, out var required))
            {
                problems.Add($"{stage.LocationId}: no content location");
                return;
            }

            var actual = new HashSet<string>();
            foreach (var spot in stage.Spots)
            {
                actual.Add(spot.SpotId);
                if (!required.Contains(spot.SpotId))
                {
                    problems.Add($"{stage.LocationId}: unexpected {spot.SpotId}");
                }
            }

            foreach (var spot in required)
            {
                if (!actual.Contains(spot))
                {
                    problems.Add($"{stage.LocationId}: missing {spot}");
                }
            }
        }

        private static HashSet<string> ParseHotspotIds(string yaml)
        {
            var result = new HashSet<string>();
            foreach (Match id in Regex.Matches(
                yaml,
                @"\b(?:spot|cont):[\w.]+"
            ))
            {
                result.Add(id.Value);
            }
            return result;
        }
    }
}
