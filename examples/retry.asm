# Start with command 0x30 for automatic retry.
HIGH 15     # leave time between selects
LOW 1       # select the encoder
WAIT_HIGH 5 # observe up to five synchronized samples
HALT        # release select after a match
