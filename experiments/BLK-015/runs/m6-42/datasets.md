# Which public datasets can inform admission?

The [Mistral KV benchmark by Filipe Oliveira](https://huggingface.co/datasets/filipecosta90/mistral-kv-cache-8k-fp8/blob/eab548215684005dc2559c3b6c086b29d4c219b4/README.md)
contains eight fixed FP8 captures across two models and four inputs.
The [manifest](https://huggingface.co/datasets/filipecosta90/mistral-kv-cache-8k-fp8/blob/eab548215684005dc2559c3b6c086b29d4c219b4/manifest.json)
SHA-256 was 514dc2d583a496c1191f50c3574083947197cd5689e0ce33a0102d00c8e112aa.
All eight declared payload digests matched the [Hub LFS metadata](https://huggingface.co/api/datasets/filipecosta90/mistral-kv-cache-8k-fp8/revision/eab548215684005dc2559c3b6c086b29d4c219b4?blobs=true).
Their sizes agree with 128 groups × two panels × 32 or 40 layers ×
67,584 bytes per record. These checks cover metadata only. No binary
payloads were fetched or republished.

The lab can reuse the 8,192-token length. The 64-token grouping also
suggests an interesting boundary, though the two systems use it for
different purposes. The scheduler requires exact token identities, salt,
available ranks and arrival order. The Mistral captures supply none of
that request history. BLK-015 uses synthetic IDs throughout. At exactly
8,192 tokens the strict prefix excludes the last token, so the owner
index considers 127 complete blocks. Appending one token makes all 128
blocks eligible. Both synthetic cases have a full eligible hit on every
job. Their timing cannot establish a typical hit rate.

The captures are useful for a separate lossless compression and
transfer experiment. Verify each file locally before use, preserve the
FP8 bytes and scale bytes exactly, count framing and selection costs,
and time encode, transfer and decode separately. Recovery of the
already quantized representation says nothing about original FP16
fidelity. Keep 7B and 24B results separate. Hardware and model
differences confound comparisons. Consult the dataset card for
attribution and terms.

## Other public datasets checked

The five DBpedia variants have document IDs, titles, text and
embeddings. They could supply natural-language documents for a
synthetic retrieval workload with a fixed tokenizer, prompt template,
document schedule and explicit tenant IDs. Embedding similarity alone
does not determine exact-prefix equality. No document text, vectors or
user activity from these datasets were used for this run.

- [3072d schema](https://huggingface.co/api/datasets/filipecosta90/dbpedia-openai-1M-text-embedding-3-large-3072d/revision/60237efd346db0d7136e750cfa43cdb2c67cbd85)
- [512d schema](https://huggingface.co/api/datasets/filipecosta90/dbpedia-openai-1M-text-embedding-3-large-512d/revision/0b04c7c6783ebc88eb4a56b378c56b4d70ea6c9e)
- [1536d schema](https://huggingface.co/api/datasets/filipecosta90/dbpedia-openai-1M-text-embedding-3-large-1536d/revision/deb0152f3ea6cb6a6a0876fb9edf9064b9a91edf)
- [2048d schema](https://huggingface.co/api/datasets/filipecosta90/dbpedia-openai-1M-text-embedding-3-large-2048d/revision/fb8446c1e73dd3578ee1dbc32f22c4192dcbb98b)
- [1024d schema](https://huggingface.co/api/datasets/filipecosta90/dbpedia-openai-1M-text-embedding-3-large-1024d/revision/2c0c14d83334bb43a3c369640770ad08af1065d9)
