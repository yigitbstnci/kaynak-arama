---
{
  "title": "Harbor notebook export decision",
  "summary": "The selected line-oriented export format and the separation of binary attachments from notebook records."
}
---

# Harbor notebook — export decision

Harbor is a fictional notebook for coastal observations. A single observation may include a timestamp, free text and a local image reference. The notebook needs a readable export that can be appended without rewriting earlier records.

We chose JSON Lines for the Harbor notebook export: each observation is one UTF-8 JSON object on a separate line. CSV was rejected because nested observations would require a separate escaping convention. The export is a snapshot, not a live synchronization channel.

Image attachments remain in a sibling media directory; the JSON Lines record stores a relative path. Copy the directory together with the export when moving it to another machine. Do not embed image bytes in the text file.

The import command and automatic conflict resolution were not decided in this meeting.
