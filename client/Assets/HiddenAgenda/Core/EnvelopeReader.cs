using HA.Core.Generated;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using UnityEngine;

namespace HiddenAgenda
{
    public static class EnvelopeReader
    {
        public static T Deserialize<T>(string json)
        {
            return JsonConvert.DeserializeObject<T>(json, Converter.Settings);
        }

        public static string Serialize(object value)
        {
            return JsonConvert.SerializeObject(value, Converter.Settings);
        }

        public static (Envelope Header, object Payload) Read(string json)
        {
            var raw = JObject.Parse(json);
            var type = raw.Value<string>("type") ?? string.Empty;
            var payload = raw["payload"];
            if (!IsKnownType(type))
            {
                Debug.LogWarning($"Unknown envelope type '{type}'.");
                return (
                    new Envelope
                    {
                        Seq = raw.Value<long?>("seq"),
                        T = raw.Value<long>("t"),
                        Type = TypeEnum.SystemPing
                    },
                    raw
                );
            }

            var headerJson = (JObject)raw.DeepClone();
            headerJson["payload"] = JObject.Parse("{}");
            var header = JsonConvert.DeserializeObject<Envelope>(
                headerJson.ToString(Formatting.None),
                Converter.Settings
            );
            return (header, ReadPayload(type, payload));
        }

        private static object ReadPayload(string type, JToken payload)
        {
            return type switch
            {
                "view.delta" => As<ViewDelta>(payload),
                "timelapse.line" => As<LogLine>(payload),
                "dialogue.line" => As<DialogueLine>(payload),
                "dialogue.token" => As<DialogueTokenPayload>(payload),
                "dialogue.emotion" => As<DialogueEmotionPayload>(payload),
                "feed.cue" => As<FeedCue>(payload),
                "action.accepted" => As<ActionAcceptedPayload>(payload),
                "action.completed" => As<ActionCompletedPayload>(payload),
                "action.interrupted" => As<ActionInterruptedPayload>(payload),
                "run.progress" => As<RunProgressPayload>(payload),
                "run.ready" => As<RunReadyPayload>(payload),
                "run.failed" or "system.resync" => As<MessagePayload>(payload),
                "run.ended" => As<RunEndedPayload>(payload),
                "meeting.turn" => As<MeetingTurnPayload>(payload),
                "meeting.nomination" => As<Nomination>(payload),
                "meeting.vote" => As<MeetingVotePayload>(payload),
                "meeting.resolution" => As<MeetingResolutionPayload>(payload),
                "reaction.prompt" => As<ReactionSlice>(payload),
                "radio.reply" => As<RadioLine>(payload),
                "overheard.line" => As<OverheardLine>(payload),
                "alert" => As<Alert>(payload),
                "debrief.section_ready" => As<DebriefSectionReadyPayload>(payload),
                "system.ping" => As<PingPayload>(payload),
                "system.status" => As<SystemStatusPayload>(payload),
                _ => throw new JsonSerializationException($"Unknown envelope type '{type}'.")
            };
        }

        private static T As<T>(JToken token)
        {
            return token.ToObject<T>(JsonSerializer.Create(Converter.Settings));
        }

        private static bool IsKnownType(string type)
        {
            return type is
                "view.delta" or
                "timelapse.line" or
                "dialogue.line" or
                "dialogue.token" or
                "dialogue.emotion" or
                "feed.cue" or
                "action.accepted" or
                "action.completed" or
                "action.interrupted" or
                "run.progress" or
                "run.ready" or
                "run.failed" or
                "system.resync" or
                "run.ended" or
                "meeting.turn" or
                "meeting.nomination" or
                "meeting.vote" or
                "meeting.resolution" or
                "reaction.prompt" or
                "radio.reply" or
                "overheard.line" or
                "alert" or
                "debrief.section_ready" or
                "system.ping" or
                "system.status";
        }
    }
}
