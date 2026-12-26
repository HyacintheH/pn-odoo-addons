"""Posts to the Facebook page and the Instagram account through Buffer."""

from .http import ServiceError, UncertainError, call

ENDPOINT = "https://api.buffer.com"
METADATA = {
    "facebook": {"facebook": {"type": "post"}},
    "instagram": {"instagram": {"type": "post", "shouldShareToFeed": True}},
}
CREATE = """
mutation CreatePost($input: CreatePostInput!) {
  createPost(input: $input) {
    ... on PostActionSuccess { post { id } }
    ... on MutationError { message }
  }
}
"""
ORGANIZATIONS = "query { account { organizations { id } } }"
CHANNELS = """
query Channels($input: ChannelsInput!) {
  channels(input: $input) { id name service }
}
"""
STATUS = """
query Post($input: PostInput!) {
  post(input: $input) { status externalLink error { message } }
}
"""


def _query(key, query, variables=None):
    data = call(
        "POST",
        ENDPOINT,
        service="Buffer",
        read_timeout=40,
        headers={"Authorization": f"Bearer {key}"},
        json={"query": query, "variables": variables or {}},
    )
    if data.get("errors"):
        message = str(data["errors"][0].get("message", ""))[:300]
        raise ServiceError(f"Buffer: {message}")
    return data.get("data") or {}


def find_channel(key, network):
    """The only channel of a network. Several ones would be a guess: refuse."""
    account = _query(key, ORGANIZATIONS).get("account") or {}
    channels = []
    for organization in account.get("organizations") or []:
        variables = {"input": {"organizationId": organization["id"]}}
        channels += _query(key, CHANNELS, variables).get("channels") or []
    matching = [c for c in channels if c.get("service") == network]
    if len(matching) != 1:
        names = ", ".join(f"{c.get('name')} ({c['id']})" for c in matching)
        raise ServiceError(
            f"Buffer: {len(matching)} channels for {network}, 1 expected. {names}"
        )
    return matching[0]["id"]


def create_post(key, channel_id, network, text, image_url):
    """Publish now and return the identifier given by Buffer."""
    values = {
        "channelId": channel_id,
        "text": text,
        "schedulingType": "automatic",
        "mode": "shareNow",
        "needsApproval": False,
        "metadata": METADATA[network],
        "assets": [{"image": {"url": image_url}}] if image_url else [],
    }
    result = _query(key, CREATE, {"input": values}).get("createPost") or {}
    if result.get("message"):
        raise ServiceError(f"Buffer: {result['message'][:300]}")
    post_id = (result.get("post") or {}).get("id")
    if not post_id:
        raise UncertainError("Buffer: no post identifier in the answer")
    return post_id


def post_status(key, post_id):
    return _query(key, STATUS, {"input": {"id": post_id}}).get("post") or {}
