# Deployment

One process runs behind the head office web proxy. All shops go through that proxy. It
is an ordinary shared HTTP cache: it keeps every answer that the standard HTTP headers
allow it to keep and share, and it knows nothing about our own headers unless the
standard ones tell it. Tills keep the last answer and send its `ETag` along.

Restarts happen at night. The data file is backed up after each restart.

Requests are handled in threads, and changes come in during opening hours.
