using System.Collections.Generic;
using HA.Core.Generated;

namespace HiddenAgenda.UI
{
    public sealed class DebriefModel
    {
        public string Headline { get; private set; }
        public List<DebriefSectionRef> Manifest { get; } = new();
        public Dictionary<Id, DebriefSection> Sections { get; } = new();

        public void SetManifest(DebriefManifest manifest)
        {
            Headline = manifest.Headline;
            Manifest.Clear();
            Manifest.AddRange(manifest.Sections);
        }

        public void Add(DebriefSection section)
        {
            Sections[section.Id] = section;
        }
    }
}
