import re


EIP_PATTERN = re.compile(
    r"EIP\s*\((\d+)\):\s*([0-9A-Fa-f]{8})"
)

DATA_PATTERN = re.compile(
    r"dstM:\s*([0-9A-Fa-f]{8}|--------)\s+([0-9A-Fa-f]{8}|--------)"
    r".*?srcM:\s*([0-9A-Fa-f]{8}|--------)\s+([0-9A-Fa-f]{8}|--------)"
)


def parse_data_address(address, data):
    # Ignore missing, invalid, and zero addresses.
    if address == "--------" or data == "--------":
        return None

    value = int(address, 16)

    if value == 0:
        return None

    return value


def read_trace(trace_file):
    # Read the two-line instruction records.
    with open(trace_file, "r", encoding="utf-8", errors="ignore") as file:
        while True:
            eip_line = file.readline()

            if not eip_line:
                break

            match = EIP_PATTERN.search(eip_line)

            if not match:
                continue

            instruction_length = int(match.group(1))
            eip_address = int(match.group(2), 16)

            data_line = file.readline()

            if not data_line:
                break

            data_match = DATA_PATTERN.search(data_line)

            dst_address = None
            src_address = None

            if data_match:
                dst_address = parse_data_address(
                    data_match.group(1),
                    data_match.group(2)
                )

                src_address = parse_data_address(
                    data_match.group(3),
                    data_match.group(4)
                )

            yield {
                "eip": eip_address,
                "length": instruction_length,
                "dst": dst_address,
                "src": src_address
            }
