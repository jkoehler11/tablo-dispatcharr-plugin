"""Restore the plain Tablo streams, add the captioned ones, and create channels.

Dispatcharr keys a Stream on tvg_id alone, so the captioned entries publish
tvg-id "<CALL>-CC"; the Channel keeps the plain call sign so the same XMLTV
entry still applies.
"""
from apps.channels.models import Channel, Stream, ChannelStream, StreamProfile
from apps.m3u.models import M3UAccount
from apps.m3u.tasks import refresh_single_m3u_account

BRIDGE = "http://192.168.86.30:8050"
plain = M3UAccount.objects.get(id=32)
cc = M3UAccount.objects.get(id=34)

plain.server_url = BRIDGE + "/playlist.m3u"
plain.save()
refresh_single_m3u_account(plain.id)
print("plain:", [(s.tvg_id, s.url) for s in
                 Stream.objects.filter(m3u_account=plain, is_stale=False).order_by("stream_chno")])

cc.server_url = BRIDGE + "/playlist.m3u?cc=1"
cc.is_active = True
cc.save()
refresh_single_m3u_account(cc.id)
print("cc:", [(s.tvg_id, s.url) for s in
              Stream.objects.filter(m3u_account=cc, is_stale=False).order_by("stream_chno")])

profile = StreamProfile.objects.get(name="Proxy")
made = []
for s in Stream.objects.filter(m3u_account=cc, is_stale=False).order_by("stream_chno"):
    try:
        number = float(s.stream_chno or 0) or None
    except (TypeError, ValueError):
        number = None
    guide_id = (s.tvg_id or "").replace("-CC", "") or None
    name = s.name if s.name.endswith("CC") else "%s CC" % s.name
    chan = Channel.objects.filter(name=name, auto_created_by=cc).first()
    if chan is None:
        chan = Channel.objects.create(channel_number=(100 + number) if number else 0,
                                      name=name, tvg_id=guide_id,
                                      channel_group=s.channel_group,
                                      stream_profile=profile, auto_created=True,
                                      auto_created_by=cc)
        made.append((chan.channel_number, chan.name, guide_id))
    if not ChannelStream.objects.filter(channel=chan, stream=s).exists():
        ChannelStream.objects.create(channel=chan, stream=s, order=0)

print("created:", made)
for c in Channel.objects.order_by("channel_number"):
    links = [cs.stream.url for cs in ChannelStream.objects.filter(channel=c).select_related("stream")]
    print("%-7s %-22s tvg=%-9s profile=%s %s" % (c.channel_number, c.name, c.tvg_id,
                                                 c.stream_profile_id, links))
