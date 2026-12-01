import math

BUS_SIZE = 4

INSTRUCTION_HIT_CYCLES = 1
INSTRUCTION_EXECUTION_CYCLES = 2

DATA_HIT_CYCLES = 1
EFFECTIVE_ADDRESS_CYCLES = 1

PAGE_FAULT_CYCLES = 100
MEMORY_READ_CYCLES = 4


class CPICalculator:

    def __init__(self, block_size):
        if block_size <= 0:
            raise ValueError("Block size must be positive.")

        self.block_size = block_size

        self.total_cycles = 0
        self.instruction_cycles = 0
        self.data_cycles = 0
        self.execution_cycles = 0
        self.effective_address_cycles = 0
        self.page_fault_cycles = 0

        self.instruction_count = 0

    def calculate_miss_penalty(self):
        # Memory transfers 4 bytes at a time.
        memory_reads = math.ceil(self.block_size / BUS_SIZE)

        return memory_reads * MEMORY_READ_CYCLES

    def record_cache_access(self, hit, access_type):
        # Calculate the cost of one cache-block access.
        if hit:
            cycles = (
                INSTRUCTION_HIT_CYCLES
                if access_type == "instruction"
                else DATA_HIT_CYCLES
            )
        else:
            cycles = self.calculate_miss_penalty()

        self.total_cycles += cycles

        if access_type == "instruction":
            self.instruction_cycles += cycles
        else:
            self.data_cycles += cycles

        return cycles

    def record_instruction_execution(self):
        self.total_cycles += INSTRUCTION_EXECUTION_CYCLES
        self.execution_cycles += INSTRUCTION_EXECUTION_CYCLES

    def record_effective_address(self):
        self.total_cycles += EFFECTIVE_ADDRESS_CYCLES
        self.effective_address_cycles += EFFECTIVE_ADDRESS_CYCLES

    def record_page_fault(self):
        self.total_cycles += PAGE_FAULT_CYCLES
        self.page_fault_cycles += PAGE_FAULT_CYCLES

    def record_instruction(self):
        self.instruction_count += 1

    def get_cpi(self):
        if self.instruction_count == 0:
            return 0.0

        return self.total_cycles / self.instruction_count

    def get_results(self):
        return {
            "total_cycles": self.total_cycles,
            "instruction_cycles": self.instruction_cycles,
            "data_cycles": self.data_cycles,
            "execution_cycles": self.execution_cycles,
            "effective_address_cycles": self.effective_address_cycles,
            "page_fault_cycles": self.page_fault_cycles,
            "instruction_count": self.instruction_count,
            "cpi": self.get_cpi()
        }
