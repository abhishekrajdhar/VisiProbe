# Read first: this folder compares two inference configurations

The folder name says "quantization". The comparison in it is between two runs of `google/gemma-3-4b-it` that differ in
**two** things: weight format (4-bit NF4 against bfloat16) and compute precision (float32 against bfloat16). The
difference between them cannot be assigned to quantization.

The Phase 5 audit also found that 12 of the net 15 tasks separating the runs are one question type to which the two
runs give opposite fixed replies. With that type left out the runs are within a point of each other.

See `../../phase5_validation/PRECISION.md`. The files here are unchanged.
