import os


def write_results(team_number, trace_files, inputs, cache_results, memory_results, run_number, output_directory):
    policy_map = {"RR": "Round Robin", "RND": "Random"}
    display_policy = policy_map.get(inputs["replacement_policy"], inputs["replacement_policy"])

    lines = [
        "MILESTONE #1: Input Parameters and Calculated Values",
        f"Cache Simulator - CS 3853 – Team #{team_number}",
        "Trace File(s):"
    ]

    for file in trace_files:
        lines.append(f"   {file}")

    lines.extend([
        "***** Cache Input Parameters *****",
        "",
        f"Cache Size:                {inputs['cache_size_kb']} KB",
        f"Block Size:                {inputs['block_size']} bytes",
        f"Associativity:             {inputs['associativity']}",
        f"Replacement Policy:        {display_policy}",
        f"Physical Memory:           {inputs['physical_memory_mb']} MB",
        f"Percent Memory Used by System: {inputs['os_percent']:.1f}%",
        f"Instructions / Time Slice: {inputs['instructions_per_time_slice']}",
        "",
        "***** Cache Calculated Values *****",
        "",
        f"Total # Blocks:            {cache_results['total_blocks']}",
        f"Tag Size:                  {cache_results['tag_bits']} bits",
        f"Index Size:                {cache_results['index_bits']} bits",
        f"Total # Rows:              {cache_results['total_rows']}",
        f"Overhead Size:             {cache_results['overhead_bytes']} bytes",
        f"Implementation Memory Size: {cache_results['implementation_kb']:.2f} KB ({cache_results['implementation_bytes']} bytes)",
        f"Cost:                      ${cache_results['cost']:.2f} @ $0.07 per KB",
        "",
        "***** Physical Memory Calculated Values *****",
        "",
        f"Number of Physical Pages:  {memory_results['total_physical_pages']}",
        f"Number of Pages for System: {memory_results['os_reserved_pages']}",
        f"Size of Page Table Entry:  {memory_results['page_table_entry_bits']} bits",
        f"Total RAM for Page Table(s): {memory_results['page_table_ram_bytes']} bytes",
    ])

    output_content = "\n".join(lines)

    os.makedirs(output_directory, exist_ok=True)
    filename = f"Team_{team_number}_Sim_{run_number}_M#3.txt"
    filepath = os.path.join(output_directory, filename)

    with open(filepath, "w", encoding="utf-8") as file:
        file.write(output_content)

    return filepath

def append_m2_results(
    output_file,
    memory_results,
    statistics,
    process_usage
):
    with open(output_file, "a", encoding="utf-8") as file:
        file.write("\n\n")
        file.write("MILESTONE 2 - VIRTUAL MEMORY RESULTS\n")
        file.write("-------------------------------------\n")

        file.write(
            f"Physical Pages Used By SYSTEM: "
            f"{memory_results['os_reserved_pages']}\n"
        )

        file.write(
            f"Pages Available to User: "
            f"{memory_results['user_available_pages']}\n"
        )

        file.write(
            f"Virtual Pages Mapped: "
            f"{statistics['virtual_pages_mapped']}\n"
        )

        file.write(
            f"Page Table Hits: "
            f"{statistics['page_table_hits']}\n"
        )

        file.write(
            f"Pages from Free: "
            f"{statistics['pages_from_free']}\n"
        )

        file.write(
            f"Total Page Faults: "
            f"{statistics['total_page_faults']}\n"
        )

        file.write("\nPAGE TABLE USAGE PER PROCESS\n")
        file.write("----------------------------\n")

        for usage in process_usage:
            file.write(
                f"Process {usage['process_id'] + 1}:\n"
            )

            file.write(
                f"Used Page Table Entries: "
                f"{usage['used_page_table_entries']}\n"
            )

            file.write(
                f"Page Table Wasted: "
                f"{usage['page_table_wasted']:.2f} bytes\n\n"
            )


def append_m3_results(
    output_file,
    cache_statistics,
    cpi_results,
    simulation_statistics,
):
    total_accesses = cache_statistics["total_accesses"]
    hits = cache_statistics["hits"]
    misses = cache_statistics["misses"]

    hit_rate = (
        hits / total_accesses * 100
        if total_accesses else 0
    )

    miss_rate = (
        misses / total_accesses * 100
        if total_accesses else 0
    )

    with open(output_file, "a", encoding="utf-8") as file:
        file.write("\n\n")
        file.write("MILESTONE #3: CACHE SIMULATION RESULTS\n")
        file.write("--------------------------------------\n")

        file.write(
            f"Total Cache Accesses: {total_accesses} "
            f"(Total Addresses: {simulation_statistics['total_addresses']})\n"
        )

        file.write(
            f"Instruction Bytes: "
            f"{simulation_statistics['instruction_bytes']}\n"
        )

        file.write(
            f"SrcDst Bytes: "
            f"{simulation_statistics['srcdst_bytes']}\n"
        )

        file.write(f"Cache Hits: {hits}\n")
        file.write(f"Cache Misses: {misses}\n")

        file.write(
            f"Compulsory Misses: "
            f"{cache_statistics['compulsory_misses']}\n"
        )

        file.write(
            f"Conflict Misses: "
            f"{cache_statistics['conflict_misses']}\n"
        )

        file.write(f"Hit Rate: {hit_rate:.2f}%\n")
        file.write(f"Miss Rate: {miss_rate:.2f}%\n")

        file.write(f"CPI: {cpi_results['cpi']:.4f}\n")
        file.write(f"Total Cycles: {cpi_results['total_cycles']}\n")

        file.write(
            f"Unused Cache Space: "
            f"{cache_statistics['unused_cache_space']} bytes\n"
        )

        file.write(
            f"Waste Cost: "
            f"${cache_statistics['waste_cost']:.2f}\n"
        )

        file.write(
            f"Unused Cache Blocks: "
            f"{cache_statistics['unused_blocks']}\n"
        )

        file.write("\nCPI CYCLE BREAKDOWN\n")
        file.write("-------------------\n")

        file.write(
            f"Instruction Access Cycles: "
            f"{cpi_results['instruction_cycles']}\n"
        )

        file.write(
            f"Data Access Cycles: "
            f"{cpi_results['data_cycles']}\n"
        )

        file.write(
            f"Instruction Execution Cycles: "
            f"{cpi_results['execution_cycles']}\n"
        )

        file.write(
            f"Effective Address Cycles: "
            f"{cpi_results['effective_address_cycles']}\n"
        )

        file.write(
            f"Page Fault Cycles: "
            f"{cpi_results['page_fault_cycles']}\n"
        )

        file.write(
            f"Instructions Processed: "
            f"{cpi_results['instruction_count']}\n"
        )
