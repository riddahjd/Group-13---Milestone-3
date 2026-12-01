import argparse
import sys
from pathlib import Path

from cache_calculations import calculate_cache
from memory_calculations import calculate_memory
from output import (
    write_results,
    append_m2_results,
    append_m3_results
)

from page_table import PageTable
from physical_memory import PhysicalMemory
from trace_reader import read_trace
from cpi_calculator import CPICalculator
from cache import Cache


TEAM_NUMBER = "13"
PAGE_SIZE = 4096
DATA_ACCESS_SIZE = 4


def parse_time_slice(value):
    try:
        number = int(value)

        if number == -1 or number > 0:
            return number

        raise argparse.ArgumentTypeError(
            "Time slice must be -1 or a positive integer."
        )

    except ValueError:
        raise argparse.ArgumentTypeError(
            "Time slice must be an integer."
        )


def build_parser():
    parser = argparse.ArgumentParser(
        description="Virtual Memory and Cache Simulator"
    )

    parser.add_argument(
        "-s", "--cache-size",
        type=int,
        required=True,
        help="Cache size in KB"
    )

    parser.add_argument(
        "-b", "--block-size",
        type=int,
        required=True,
        help="Cache block size in bytes"
    )

    parser.add_argument(
        "-a", "--associativity",
        type=int,
        required=True,
        help="Cache associativity"
    )

    parser.add_argument(
        "-r", "--replacement",
        choices=["RR", "RND"],
        required=True,
        help="Cache replacement policy"
    )

    parser.add_argument(
        "-p", "--physical-memory",
        type=int,
        required=True,
        help="Physical memory size in MB"
    )

    parser.add_argument(
        "-u", "--os-percent",
        type=float,
        required=True,
        help="Percentage of physical memory reserved for the OS"
    )

    parser.add_argument(
        "-n", "--time-slice",
        type=parse_time_slice,
        required=True,
        help="Instructions per time slice; use -1 for all instructions"
    )

    parser.add_argument(
        "-f", "--trace",
        action="append",
        required=True,
        help="Trace file (provide 1 to 3 trace files)"
    )

    parser.add_argument(
        "--run",
        type=int,
        choices=[1, 2, 3],
        default=1,
        help="Simulation output number"
    )

    return parser


def validate_arguments(args):
    if args.cache_size <= 0:
        raise ValueError("Cache size must be positive.")

    if args.block_size not in (4, 8, 16, 32, 64):
        raise ValueError("Invalid cache block size.")

    if args.associativity not in (1, 2, 4, 8, 16):
        raise ValueError("Invalid associativity.")

    if args.physical_memory <= 0:
        raise ValueError("Physical memory must be positive.")

    if not 0 <= args.os_percent <= 100:
        raise ValueError("OS percentage must be between 0 and 100.")

    if not 1 <= len(args.trace) <= 3:
        raise ValueError("Provide between 1 and 3 trace files.")

    for trace_file in args.trace:
        if not Path(trace_file).is_file():
            raise FileNotFoundError(
                f"Trace file not found: {trace_file}"
            )


def initialize_statistics():
    return {
        "virtual_pages_mapped": 0,
        "page_table_hits": 0,
        "pages_from_free": 0,
        "total_page_faults": 0,
        "total_addresses": 0,
        "instruction_bytes": 0,
        "srcdst_bytes": 0
    }


def initialize_processes(trace_files):
    processes = []

    for process_id, trace_file in enumerate(trace_files):
        process = {
            "process_id": process_id,
            "trace_file": trace_file,
            "instruction_iterator": iter(read_trace(trace_file)),
            "page_table": PageTable(process_id),
            "instructions_processed": 0,
            "finished": False,
            "final_page_table_usage": None
        }

        processes.append(process)

    return processes


def translate_address(
    process,
    processes,
    virtual_address,
    physical_memory,
    cache,
    cpi,
    statistics
):
    # Convert a virtual address into a physical address.
    virtual_page = virtual_address // PAGE_SIZE
    page_offset = virtual_address % PAGE_SIZE

    page_table = process["page_table"]

    statistics["virtual_pages_mapped"] += 1

    physical_page = page_table.lookup(virtual_page)

    if physical_page is not None:
        statistics["page_table_hits"] += 1

    else:
        # Every unmapped virtual page causes a page fault.
        statistics["total_page_faults"] += 1
        cpi.record_page_fault()

        allocation = physical_memory.allocate(
            process["process_id"],
            virtual_page
        )

        physical_page = allocation["physical_page"]

        evicted_process_id = allocation["evicted_process_id"]
        evicted_virtual_page = allocation["evicted_virtual_page"]

        if evicted_process_id is None:
            statistics["pages_from_free"] += 1

        else:
            # Invalidate cache blocks belonging to the reclaimed frame.
            cache.invalidate_page(physical_page)

            # Remove the old virtual-to-physical mapping.
            for old_process in processes:
                if old_process["process_id"] == evicted_process_id:
                    old_process["page_table"].unmap_page(
                        evicted_virtual_page
                    )
                    break

        page_table.map_page(
            virtual_page,
            physical_page
        )

    return physical_page * PAGE_SIZE + page_offset


def access_physical_range(
    physical_address,
    size,
    access_type,
    cache,
    cpi,
    block_size
):
    # Process each cache block touched by this memory range.
    current_address = physical_address
    remaining = size

    while remaining > 0:
        bytes_remaining = (
            block_size - (current_address % block_size)
        )

        bytes_to_access = min(
            remaining,
            bytes_remaining
        )

        # Cache access returns True for a hit and False for a miss.
        hit = cache.access(current_address)

        cpi.record_cache_access(
            hit,
            access_type
        )

        current_address += bytes_to_access
        remaining -= bytes_to_access


def process_memory_range(
    process,
    processes,
    virtual_address,
    size,
    access_type,
    physical_memory,
    cache,
    cpi,
    statistics,
    block_size
):
    # Split an access when it crosses a virtual page boundary.
    current_address = virtual_address
    remaining = size

    while remaining > 0:
        page_offset = current_address % PAGE_SIZE

        bytes_in_page = min(
            remaining,
            PAGE_SIZE - page_offset
        )

        physical_address = translate_address(
            process,
            processes,
            current_address,
            physical_memory,
            cache,
            cpi,
            statistics
        )

        access_physical_range(
            physical_address,
            bytes_in_page,
            access_type,
            cache,
            cpi,
            block_size
        )

        current_address += bytes_in_page
        remaining -= bytes_in_page


def process_instruction(
    process,
    processes,
    instruction,
    physical_memory,
    cache,
    cpi,
    statistics,
    block_size
):
    eip = instruction["eip"]
    instruction_length = instruction["length"]

    if instruction_length <= 0:
        raise ValueError("Instruction length must be positive.")

    # Count the instruction.
    cpi.record_instruction()

    statistics["total_addresses"] += 1
    statistics["instruction_bytes"] += instruction_length

    # Fetch the instruction from memory.
    process_memory_range(
        process,
        processes,
        eip,
        instruction_length,
        "instruction",
        physical_memory,
        cache,
        cpi,
        statistics,
        block_size
    )

    # Add the instruction execution cost.
    cpi.record_instruction_execution()

    # Process destination memory access.
    dst_address = instruction.get("dst")

    if dst_address is not None:
        statistics["total_addresses"] += 1
        statistics["srcdst_bytes"] += DATA_ACCESS_SIZE

        cpi.record_effective_address()

        process_memory_range(
            process,
            processes,
            dst_address,
            DATA_ACCESS_SIZE,
            "data",
            physical_memory,
            cache,
            cpi,
            statistics,
            block_size
        )

    # Process source memory access.
    src_address = instruction.get("src")

    if src_address is not None:
        statistics["total_addresses"] += 1
        statistics["srcdst_bytes"] += DATA_ACCESS_SIZE

        cpi.record_effective_address()

        process_memory_range(
            process,
            processes,
            src_address,
            DATA_ACCESS_SIZE,
            "data",
            physical_memory,
            cache,
            cpi,
            statistics,
            block_size
        )

    process["instructions_processed"] += 1


def finish_process(process, physical_memory, cache):
    # Save page table usage before freeing the process pages.
    process["final_page_table_usage"] = (
        process["page_table"].get_usage()
    )

    # Release the process's physical pages.
    freed_pages = physical_memory.free_process(
        process["process_id"]
    )

    # Invalidate cache blocks for every released physical page.
    for physical_page in freed_pages:
        cache.invalidate_page(physical_page)

    process["finished"] = True


def run_scheduler(
    processes,
    instructions_per_time_slice,
    physical_memory,
    cache,
    cpi,
    statistics,
    block_size
):
    # Give each process its assigned instruction time slice.
    while any(not process["finished"] for process in processes):

        for process in processes:
            if process["finished"]:
                continue

            instructions_executed = 0

            while (
                instructions_per_time_slice == -1
                or instructions_executed < instructions_per_time_slice
            ):
                try:
                    instruction = next(
                        process["instruction_iterator"]
                    )

                except StopIteration:
                    finish_process(
                        process,
                        physical_memory,
                        cache
                    )
                    break

                process_instruction(
                    process,
                    processes,
                    instruction,
                    physical_memory,
                    cache,
                    cpi,
                    statistics,
                    block_size
                )

                instructions_executed += 1


def calculate_process_usage(processes, memory_results):
    process_usage = []

    entries_per_process = memory_results.get(
        "page_table_entries_per_process",
        512 * 1024
    )

    entry_bits = memory_results["page_table_entry_bits"]

    total_table_bytes = (
        entries_per_process * entry_bits
    ) / 8

    for process in processes:
        usage = process["final_page_table_usage"]

        used_entries = usage["used_entries"]

        used_bytes = (
            used_entries * entry_bits
        ) / 8

        wasted_bytes = total_table_bytes - used_bytes

        process_usage.append({
            "process_id": process["process_id"],
            "used_page_table_entries": used_entries,
            "page_table_wasted": wasted_bytes
        })

    return process_usage


def run_simulation(args):
    validate_arguments(args)

    # Calculate the M1 cache values.
    cache_results = calculate_cache(
        cache_size_kb=args.cache_size,
        block_size=args.block_size,
        associativity=args.associativity,
        physical_memory_mb=args.physical_memory
    )

    # Calculate the M1 physical memory values.
    memory_results = calculate_memory(
        physical_memory_mb=args.physical_memory,
        os_percent=args.os_percent,
        num_processes=len(args.trace)
    )

    # Initialize physical memory using the existing M2 class.
    physical_memory = PhysicalMemory(
        total_pages=memory_results["total_physical_pages"],
        system_pages=memory_results["os_reserved_pages"],
        replacement_policy=args.replacement
    )

    # Initialize the M3 cache.
    cache = Cache(
        cache_size_kb=args.cache_size,
        block_size=args.block_size,
        associativity=args.associativity,
        replacement_policy=args.replacement
    )

    # Initialize the CPI calculator.
    cpi = CPICalculator(args.block_size)

    # Initialize processes and virtual memory statistics.
    processes = initialize_processes(args.trace)
    statistics = initialize_statistics()

    # Run the complete simulation.
    run_scheduler(
        processes,
        args.time_slice,
        physical_memory,
        cache,
        cpi,
        statistics,
        args.block_size
    )

    # Calculate page table usage.
    process_usage = calculate_process_usage(
        processes,
        memory_results
    )

    # Prepare M1 input parameters.
    inputs = {
        "cache_size_kb": args.cache_size,
        "block_size": args.block_size,
        "associativity": args.associativity,
        "replacement_policy": args.replacement,
        "physical_memory_mb": args.physical_memory,
        "os_percent": args.os_percent,
        "instructions_per_time_slice": args.time_slice
    }

    # Create the output file.
    output_file = write_results(
        team_number=TEAM_NUMBER,
        trace_files=args.trace,
        inputs=inputs,
        cache_results=cache_results,
        memory_results=memory_results,
        run_number=args.run,
        output_directory="output"
    )

    # Append the M2 results.
    append_m2_results(
        output_file,
        memory_results,
        statistics,
        process_usage
    )

    # Collect M3 cache and CPI statistics.
    cache_statistics = cache.get_statistics()
    cpi_results = cpi.get_results()

    # Append the M3 results.
    append_m3_results(
        output_file,
        cache_statistics,
        cpi_results,
        statistics
    )

    print("\nSimulation completed.")
    print(f"Instructions: {cpi_results['instruction_count']}")
    print(f"Cache accesses: {cache_statistics['total_accesses']}")
    print(f"Cache hits: {cache_statistics['hits']}")
    print(f"Cache misses: {cache_statistics['misses']}")
    print(f"Page faults: {statistics['total_page_faults']}")
    print(f"Total cycles: {cpi_results['total_cycles']}")
    print(f"CPI: {cpi_results['cpi']:.4f}")
    print(f"Output saved to: {output_file}")


def main():
    parser = build_parser()
    args = parser.parse_args()

    try:
        run_simulation(args)

    except (
        ValueError,
        FileNotFoundError,
        KeyError,
        AttributeError
    ) as error:
        print(f"Error: {error}")
        sys.exit(1)


if __name__ == "__main__":
    main()
