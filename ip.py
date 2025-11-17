import streamlit as st
import math
import pandas as pd
import io

# --- Page Configuration ---
# Set the page title and layout
st.set_page_config(page_title="Cache Memory Simulator", layout="wide")

# --- Title and Introduction ---
st.title("Cache Memory Simulator")
st.markdown("A tool to visualize and understand cache memory mapping techniques. Configure the cache in the sidebar and provide a memory address stream to see the performance.")

# --- Sidebar Configuration ---
st.sidebar.header("Cache Configuration")

# Checkbox to enable/disable comparison mode
comparison_mode = st.sidebar.checkbox("Enable Comparison Mode", help="Compare multiple cache configurations side-by-side")

# Initialize session state for comparison results if it doesn't exist
if 'comparison_results' not in st.session_state:
    st.session_state.comparison_results = []

# --- Cache Parameter Inputs ---
mapping_technique = st.sidebar.selectbox(
    "Mapping Technique",
    ["Direct-Mapped", "N-Way Set-Associative", "Fully Associative"]
)

cache_size = st.sidebar.number_input(
    "Cache Size (Total Lines/Blocks)",
    min_value=1,
    value=16,
    step=1
)

block_size = st.sidebar.number_input(
    "Block Size (bytes)",
    min_value=1,
    value=4,
    step=1,
    help="For simplicity, we will assume word-addressable memory, so a block size of 4 means 4 words per block. The simulator will mainly use the block address."
)

# Initialize defaults for associative mapping
n_way = 2
replacement_policy = "LRU (Least Recently Used)"

# Show N-Way input only if N-Way Set-Associative is selected
if mapping_technique == "N-Way Set-Associative":
    n_way = st.sidebar.number_input(
        "Associativity (N-Way)",
        min_value=2,
        value=2,
        step=1
    )

# Show Replacement Policy only if not Direct-Mapped
if mapping_technique != "Direct-Mapped":
    replacement_policy = st.sidebar.selectbox(
        "Replacement Policy",
        ["LRU (Least Recently Used)", "FIFO (First-In, First-Out)"]
    )

# --- Main Page UI ---
st.subheader("Memory Address Input")

# Checkbox to enable step-through mode
step_through_mode = st.checkbox("Enable Step-Through Mode", help="Step through the simulation one address at a time")

# --- Session State Initialization for Step-Through Mode ---
if 'step_index' not in st.session_state:
    st.session_state.step_index = 0
if 'step_cache' not in st.session_state:
    st.session_state.step_cache = None
if 'step_log' not in st.session_state:
    st.session_state.step_log = []
if 'step_addresses' not in st.session_state:
    st.session_state.step_addresses = []
if 'step_hits' not in st.session_state:
    st.session_state.step_hits = 0
if 'step_misses' not in st.session_state:
    st.session_state.step_misses = 0
if 'step_config' not in st.session_state:
    st.session_state.step_config = None
if 'step_access_counter' not in st.session_state:
    st.session_state.step_access_counter = 0

# --- Address Stream Input ---
preset_option = st.selectbox(
    "Choose a preset address pattern or enter custom addresses",
    ["Custom", "Sequential Access", "Random Access", "Spatial Locality", "Temporal Locality", "Mixed Pattern"]
)

preset_patterns = {
    "Sequential Access": "0, 4, 8, 12, 16, 20, 24, 28, 32, 36, 40, 44, 48, 52, 56, 60",
    "Random Access": "12, 48, 4, 60, 24, 8, 56, 16, 36, 0, 44, 28, 52, 20, 40, 32",
    "Spatial Locality": "0, 4, 8, 12, 16, 20, 24, 28, 0, 4, 8, 12, 32, 36, 40, 44",
    "Temporal Locality": "0, 4, 0, 4, 0, 4, 8, 12, 8, 12, 8, 12, 16, 20, 16, 20",
    "Mixed Pattern": "0, 4, 8, 0, 16, 20, 0, 4, 24, 28, 32, 0, 36, 40, 4, 44"
}

if preset_option != "Custom":
    address_stream_value = preset_patterns.get(preset_option, "")
    st.info(f"**{preset_option}** pattern loaded. This pattern demonstrates {preset_option.lower()} behavior in memory access.")
else:
    address_stream_value = ""

address_stream = st.text_area(
    "Enter Memory Address Stream (comma-separated)",
    value=address_stream_value,
    placeholder="0, 4, 8, 12, 0, 16, 20, 0, 4, 24, 28, 32",
    height=100,
    help="Enter memory addresses separated by commas, or select a preset pattern above."
)

# --- Simulation Control Buttons ---

# Logic for Step-Through Mode
if step_through_mode:
    col_init, col_step = st.columns([3, 3])
    with col_init:
        # Button to initialize the simulation
        if st.button("Initialize Simulation", type="primary"):
            try:
                addresses = [int(addr.strip()) for addr in address_stream.split(',') if addr.strip()]
                if addresses:
                    num_sets = 0
                    num_blocks_per_set = 0
                    
                    # Calculate cache structure based on mapping
                    if mapping_technique == "Direct-Mapped":
                        num_sets = cache_size
                        num_blocks_per_set = 1
                    elif mapping_technique == "N-Way Set-Associative":
                        num_blocks_per_set = n_way
                        num_sets = cache_size // n_way
                        if num_sets < 1:
                            st.error(f"Invalid configuration: Cache size ({cache_size}) must be at least equal to associativity ({n_way}).")
                            st.stop()
                    elif mapping_technique == "Fully Associative":
                        num_sets = 1
                        num_blocks_per_set = cache_size
                    
                    # Initialize the cache data structure
                    cache = {}
                    for set_idx in range(num_sets):
                        cache[set_idx] = []
                        for block_idx in range(num_blocks_per_set):
                            cache[set_idx].append({
                                'tag': None,
                                'valid': 0,
                                'lru_counter': 0,
                                'fifo_order': 0
                            })
                    
                    # Store simulation state in st.session_state
                    st.session_state.step_addresses = addresses
                    st.session_state.step_index = 0
                    st.session_state.step_hits = 0
                    st.session_state.step_misses = 0
                    st.session_state.step_log = []
                    st.session_state.step_access_counter = 0
                    st.session_state.step_cache = cache
                    st.session_state.step_config = {
                        'mapping_technique': mapping_technique,
                        'cache_size': cache_size,
                        'block_size': block_size,
                        'n_way': n_way,
                        'replacement_policy': replacement_policy,
                        'num_sets': num_sets,
                        'num_blocks_per_set': num_blocks_per_set
                    }
                    st.success("Simulation initialized! Use 'Next Step' to begin.")
                    st.rerun()
            except:
                st.error("Invalid address stream.")
    
    with col_step:
        # Controls for stepping through the simulation
        step_controls = st.columns([2, 2, 2])
        with step_controls[0]:
            next_disabled = st.session_state.step_cache is None or st.session_state.step_index >= len(st.session_state.step_addresses)
            if st.button("Next Step", disabled=next_disabled):
                st.session_state.step_index += 1
                st.rerun()
        with step_controls[1]:
            if st.button("Reset", disabled=st.session_state.step_cache is None):
                # Reset all session state variables to their initial state
                st.session_state.step_index = 0
                st.session_state.step_hits = 0
                st.session_state.step_misses = 0
                st.session_state.step_log = []
                st.session_state.step_access_counter = 0
                if st.session_state.step_config:
                    # Re-initialize the cache structure
                    num_sets = st.session_state.step_config['num_sets']
                    num_blocks_per_set = st.session_state.step_config['num_blocks_per_set']
                    cache = {}
                    for set_idx in range(num_sets):
                        cache[set_idx] = []
                        for block_idx in range(num_blocks_per_set):
                            cache[set_idx].append({
                                'tag': None,
                                'valid': 0,
                                'lru_counter': 0,
                                'fifo_order': 0
                            })
                    st.session_state.step_cache = cache
                st.rerun()
        with step_controls[2]:
            st.caption(f"Step: {st.session_state.step_index}/{len(st.session_state.step_addresses)}")
    
    run_button = False  # Disable full run in step mode

# Logic for Comparison Mode
elif comparison_mode:
    col_btn1, col_btn2, col_btn3 = st.columns([2, 2, 2])
    with col_btn1:
        run_button = st.button("Add to Comparison", type="primary")
    with col_btn2:
        if st.button("Clear Comparisons"):
            st.session_state.comparison_results = []
            st.rerun()
    with col_btn3:
        st.caption(f"Configurations: {len(st.session_state.comparison_results)}")

# Logic for Standard (Full) Simulation
else:
    run_button = st.button("Run Simulation", type="primary")

# --- Full Simulation Logic ---
if run_button and address_stream:
    try:
        # 1. Parse Address Stream
        addresses = [int(addr.strip()) for addr in address_stream.split(',') if addr.strip()]
        
        if not addresses:
            st.error("Please enter at least one memory address.")
        else:
            # 2. Calculate Cache Parameters
            num_sets = 0
            num_blocks_per_set = 0
            offset_bits = 0
            set_index_bits = 0
            
            offset_bits = int(math.log2(block_size)) if block_size > 1 else 0
            
            if mapping_technique == "Direct-Mapped":
                num_sets = cache_size
                num_blocks_per_set = 1
                set_index_bits = int(math.log2(num_sets)) if num_sets > 1 else 0
                
            elif mapping_technique == "N-Way Set-Associative":
                num_blocks_per_set = n_way
                num_sets = cache_size // n_way
                if num_sets < 1:
                    st.error(f"Invalid configuration: Cache size ({cache_size}) must be at least equal to associativity ({n_way}).")
                    st.stop()
                set_index_bits = int(math.log2(num_sets)) if num_sets > 1 else 0
                
            elif mapping_technique == "Fully Associative":
                num_sets = 1
                num_blocks_per_set = cache_size
                set_index_bits = 0
            
            # Display derived cache parameters
            st.subheader("Cache Parameters")
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                st.metric("Number of Sets", num_sets)
            with col2:
                st.metric("Blocks per Set", num_blocks_per_set)
            with col3:
                st.metric("Offset Bits", offset_bits)
            with col4:
                st.metric("Set Index Bits", set_index_bits)
            
            # 3. Initialize Cache Structure
            cache = {}
            for set_idx in range(num_sets):
                cache[set_idx] = []
                for block_idx in range(num_blocks_per_set):
                    cache[set_idx].append({
                        'tag': None,
                        'valid': 0,
                        'lru_counter': 0,  # For LRU
                        'fifo_order': 0   # For FIFO
                    })
            
            # 4. Initialize Counters
            hits = 0
            misses = 0
            log = []
            access_counter = 0
            
            # 5. Loop Through Addresses
            for address in addresses:
                access_counter += 1
                
                # a. Calculate block address
                block_address = address // block_size
                
                # Calculate offset
                offset = address % block_size
                
                # b. Calculate Tag, Set Index
                if mapping_technique == "Direct-Mapped":
                    set_index = block_address % num_sets
                    tag = block_address // num_sets
                    
                elif mapping_technique == "N-Way Set-Associative":
                    set_index = block_address % num_sets
                    tag = block_address // num_sets
                    
                elif mapping_technique == "Fully Associative":
                    set_index = 0  # Only one set
                    tag = block_address
                
                cache_set = cache[set_index]
                
                # c. Check for Hit
                hit = False
                hit_block_idx = -1
                
                for block_idx, block in enumerate(cache_set):
                    if block['valid'] == 1 and block['tag'] == tag:
                        hit = True
                        hit_block_idx = block_idx
                        break
                
                # d. Handle Hit
                if hit:
                    hits += 1
                    
                    if replacement_policy == "LRU (Least Recently Used)":
                        # Update LRU counter to current access time
                        cache_set[hit_block_idx]['lru_counter'] = access_counter
                    
                    # f. Log the hit
                    log.append({
                        'Step': access_counter,
                        'Address': address,
                        'Block Addr': block_address,
                        'Set': set_index,
                        'Tag': tag,
                        'Offset': offset,
                        'Result': 'HIT',
                        'Details': f"Found in Set {set_index}, Block {hit_block_idx}"
                    })
                    
                # e. Handle Miss
                else:
                    misses += 1
                    
                    # Find an empty block
                    empty_block_idx = -1
                    for block_idx, block in enumerate(cache_set):
                        if block['valid'] == 0:
                            empty_block_idx = block_idx
                            break
                    
                    if empty_block_idx != -1:
                        # Found an empty block, use it
                        replace_idx = empty_block_idx
                        replacement_reason = "Empty block"
                    else:
                        # No empty blocks, need to replace
                        if replacement_policy == "LRU (Least Recently Used)":
                            min_lru = float('inf')
                            replace_idx = 0
                            for block_idx, block in enumerate(cache_set):
                                if block['lru_counter'] < min_lru:
                                    min_lru = block['lru_counter']
                                    replace_idx = block_idx
                            replacement_reason = f"LRU replacement (old tag: {cache_set[replace_idx]['tag']})"
                            
                        else:  # FIFO
                            min_fifo = float('inf')
                            replace_idx = 0
                            for block_idx, block in enumerate(cache_set):
                                if block['fifo_order'] < min_fifo:
                                    min_fifo = block['fifo_order']
                                    replace_idx = block_idx
                            replacement_reason = f"FIFO replacement (old tag: {cache_set[replace_idx]['tag']})"
                    
                    # Place the new block in the cache
                    cache_set[replace_idx]['tag'] = tag
                    cache_set[replace_idx]['valid'] = 1
                    cache_set[replace_idx]['lru_counter'] = access_counter
                    cache_set[replace_idx]['fifo_order'] = access_counter
                    
                    # f. Log the miss
                    log.append({
                        'Step': access_counter,
                        'Address': address,
                        'Block Addr': block_address,
                        'Set': set_index,
                        'Tag': tag,
                        'Offset': offset,
                        'Result': 'MISS',
                        'Details': f"Placed in Set {set_index}, Block {replace_idx} ({replacement_reason})"
                    })
            
            # 6. Calculate Final Metrics
            total_accesses = hits + misses
            hit_ratio = (hits / total_accesses * 100) if total_accesses > 0 else 0
            miss_ratio = (misses / total_accesses * 100) if total_accesses > 0 else 0
            
            # --- Display Results ---
            st.subheader("Performance Analytics")
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Total Accesses", total_accesses)
            with col2:
                st.metric("Total Hits", hits)
            with col3:
                st.metric("Total Misses", misses)
            
            col4, col5 = st.columns(2)
            with col4:
                st.metric("Hit Ratio", f"{hit_ratio:.2f}%")
            with col5:
                st.metric("Miss Ratio", f"{miss_ratio:.2f}%")
            
            st.subheader("Visualization Charts")
            
            chart_col1, chart_col2 = st.columns(2)
            
            with chart_col1:
                st.markdown("**Hit vs Miss Distribution**")
                chart_data = {
                    'Type': ['Hits', 'Misses'],
                    'Count': [hits, misses]
                }
                st.bar_chart(chart_data, x='Type', y='Count', color='Type', use_container_width=True)
            
            with chart_col2:
                st.markdown("**Access Timeline (Hit/Miss Pattern)**")
                timeline_data = {
                    'Step': [entry['Step'] for entry in log],
                    'Result': [1 if entry['Result'] == 'HIT' else 0 for entry in log]
                }
                st.line_chart(timeline_data, x='Step', y='Result', use_container_width=True)
                st.caption("1 = HIT, 0 = MISS")
            
            st.subheader("Simulation Log")
            log_df = pd.DataFrame(log)
            st.dataframe(log_df, use_container_width=True, hide_index=True)
            
            csv_log = log_df.to_csv(index=False)
            st.download_button(
                label="Download Simulation Log as CSV",
                data=csv_log,
                file_name="cache_simulation_log.csv",
                mime="text/csv"
            )
            
            st.subheader("Final Cache State")
            cache_display = []
            for set_idx in range(num_sets):
                for block_idx, block in enumerate(cache[set_idx]):
                    cache_display.append({
                        'Set': set_idx,
                        'Block': block_idx,
                        'Valid': block['valid'],
                        'Tag': block['tag'] if block['valid'] == 1 else '-',
                        'LRU Counter': block['lru_counter'] if block['valid'] == 1 else '-',
                        'FIFO Order': block['fifo_order'] if block['valid'] == 1 else '-'
                    })
            
            cache_state_df = pd.DataFrame(cache_display)
            st.dataframe(cache_state_df, use_container_width=True, hide_index=True)
            
            csv_cache = cache_state_df.to_csv(index=False)
            st.download_button(
                label="Download Cache State as CSV",
                data=csv_cache,
                file_name="cache_final_state.csv",
                mime="text/csv"
            )
            
            # --- Complete Report Export ---
            st.subheader("Export Complete Report")
            
            report = io.StringIO()
            report.write(f"Cache Memory Simulator - Complete Report\n")
            report.write(f"{'='*50}\n\n")
            report.write(f"Configuration:\n")
            report.write(f"  Mapping Technique: {mapping_technique}\n")
            report.write(f"  Cache Size: {cache_size} blocks\n")
            report.write(f"  Block Size: {block_size} bytes\n")
            if mapping_technique == "N-Way Set-Associative":
                report.write(f"  Associativity: {n_way}-way\n")
            if mapping_technique != "Direct-Mapped":
                report.write(f"  Replacement Policy: {replacement_policy}\n")
            report.write(f"\nCache Parameters:\n")
            report.write(f"  Number of Sets: {num_sets}\n")
            report.write(f"  Blocks per Set: {num_blocks_per_set}\n")
            report.write(f"  Offset Bits: {offset_bits}\n")
            report.write(f"  Set Index Bits: {set_index_bits}\n")
            report.write(f"\nPerformance Results:\n")
            report.write(f"  Total Accesses: {total_accesses}\n")
            report.write(f"  Total Hits: {hits}\n")
            report.write(f"  Total Misses: {misses}\n")
            report.write(f"  Hit Ratio: {hit_ratio:.2f}%\n")
            report.write(f"  Miss Ratio: {miss_ratio:.2f}%\n\n")
            report.write(f"Address Stream:\n")
            report.write(f"  {', '.join(map(str, addresses))}\n\n")
            report.write(f"{'='*50}\n")
            report.write(f"\nSimulation Log:\n\n")
            report.write(log_df.to_string(index=False))
            report.write(f"\n\n{'='*50}\n")
            report.write(f"\nFinal Cache State:\n\n")
            report.write(cache_state_df.to_string(index=False))
            
            st.download_button(
                label="Download Complete Report (TXT)",
                data=report.getvalue(),
                file_name="cache_simulation_report.txt",
                mime="text/plain"
            )
            
            # --- Comparison Mode Logic ---
            if comparison_mode:
                config_name = f"{mapping_technique}"
                if mapping_technique == "N-Way Set-Associative":
                    config_name += f" ({n_way}-way)"
                if mapping_technique != "Direct-Mapped":
                    config_name += f" - {replacement_policy.split()[0]}"
                
                # Add results to session state
                st.session_state.comparison_results.append({
                    'config_name': config_name,
                    'mapping_technique': mapping_technique,
                    'cache_size': cache_size,
                    'block_size': block_size,
                    'n_way': str(n_way) if mapping_technique == "N-Way Set-Associative" else '-',
                    'replacement_policy': replacement_policy if mapping_technique != "Direct-Mapped" else '-',
                    'total_accesses': total_accesses,
                    'hits': hits,
                    'misses': misses,
                    'hit_ratio': hit_ratio,
                    'miss_ratio': miss_ratio
                })
                st.success(f"Configuration '{config_name}' added to comparison!")
            
    except ValueError as e:
        st.error(f"Invalid input: Please enter valid comma-separated integers. Error: {e}")
    except Exception as e:
        st.error(f"An error occurred during simulation: {e}")

elif run_button and not address_stream:
    st.warning("Please enter a memory address stream to run the simulation.")

# --- Step-Through Mode UI Display ---
if step_through_mode and st.session_state.step_cache is not None:
    st.divider()
    st.header("Step-Through Simulation")
    
    config = st.session_state.step_config
    addresses = st.session_state.step_addresses
    
    # Recalculate bits for display
    offset_bits = int(math.log2(config['block_size'])) if config['block_size'] > 1 else 0
    set_index_bits = int(math.log2(config['num_sets'])) if config['num_sets'] > 1 else 0
    
    st.subheader("Cache Configuration")
    cfg_col1, cfg_col2, cfg_col3, cfg_col4 = st.columns(4)
    with cfg_col1:
        st.metric("Mapping", config['mapping_technique'])
    with cfg_col2:
        st.metric("Cache Size", f"{config['cache_size']} blocks")
    with cfg_col3:
        st.metric("Block Size", f"{config['block_size']} bytes")
    with cfg_col4:
        if config['mapping_technique'] == "N-Way Set-Associative":
            st.metric("Associativity", f"{config['n_way']}-way")
        else:
            st.metric("Sets", config['num_sets'])
    
    # --- Process the current step ---
    # This logic runs only if a new step has been clicked
    if st.session_state.step_index > 0 and st.session_state.step_index > st.session_state.step_access_counter:
        step = st.session_state.step_index - 1
        
        if step < len(addresses):
            st.session_state.step_access_counter += 1
            
            address = addresses[step]
            block_address = address // config['block_size']
            offset = address % config['block_size']
            
            # Calculate Tag and Set Index
            if config['mapping_technique'] == "Direct-Mapped":
                set_index = block_address % config['num_sets']
                tag = block_address // config['num_sets']
            elif config['mapping_technique'] == "N-Way Set-Associative":
                set_index = block_address % config['num_sets']
                tag = block_address // config['num_sets']
            elif config['mapping_technique'] == "Fully Associative":
                set_index = 0
                tag = block_address
            
            cache_set = st.session_state.step_cache[set_index]
            
            # Check for Hit
            hit = False
            hit_block_idx = -1
            
            for block_idx, block in enumerate(cache_set):
                if block['valid'] == 1 and block['tag'] == tag:
                    hit = True
                    hit_block_idx = block_idx
                    break
            
            # Handle Hit
            if hit:
                st.session_state.step_hits += 1
                if config['replacement_policy'] == "LRU (Least Recently Used)":
                    cache_set[hit_block_idx]['lru_counter'] = st.session_state.step_access_counter
                st.session_state.step_log.append({
                    'Step': st.session_state.step_access_counter,
                    'Address': address,
                    'Block Addr': block_address,
                    'Set': set_index,
                    'Tag': tag,
                    'Offset': offset,
                    'Result': 'HIT',
                    'Details': f"Found in Set {set_index}, Block {hit_block_idx}"
                })
            # Handle Miss
            else:
                st.session_state.step_misses += 1
                
                empty_block_idx = -1
                for block_idx, block in enumerate(cache_set):
                    if block['valid'] == 0:
                        empty_block_idx = block_idx
                        break
                
                if empty_block_idx != -1:
                    replace_idx = empty_block_idx
                    replacement_reason = "Empty block"
                else: # Replacement needed
                    if config['replacement_policy'] == "LRU (Least Recently Used)":
                        min_lru = float('inf')
                        replace_idx = 0
                        for block_idx, block in enumerate(cache_set):
                            if block['lru_counter'] < min_lru:
                                min_lru = block['lru_counter']
                                replace_idx = block_idx
                        replacement_reason = f"LRU replacement (old tag: {cache_set[replace_idx]['tag']})"
                    else: # FIFO
                        min_fifo = float('inf')
                        replace_idx = 0
                        for block_idx, block in enumerate(cache_set):
                            if block['fifo_order'] < min_fifo:
                                min_fifo = block['fifo_order']
                                replace_idx = block_idx
                        replacement_reason = f"FIFO replacement (old tag: {cache_set[replace_idx]['tag']})"
                
                # Update cache block
                cache_set[replace_idx]['tag'] = tag
                cache_set[replace_idx]['valid'] = 1
                cache_set[replace_idx]['lru_counter'] = st.session_state.step_access_counter
                cache_set[replace_idx]['fifo_order'] = st.session_state.step_access_counter
                
                st.session_state.step_log.append({
                    'Step': st.session_state.step_access_counter,
                    'Address': address,
                    'Block Addr': block_address,
                    'Set': set_index,
                    'Tag': tag,
                    'Offset': offset,
                    'Result': 'MISS',
                    'Details': f"Placed in Set {set_index}, Block {replace_idx} ({replacement_reason})"
                })
    
    # Display current step performance
    total_step_accesses = st.session_state.step_hits + st.session_state.step_misses
    step_hit_ratio = (st.session_state.step_hits / total_step_accesses * 100) if total_step_accesses > 0 else 0
    step_miss_ratio = (st.session_state.step_misses / total_step_accesses * 100) if total_step_accesses > 0 else 0
    
    st.subheader("Current Performance")
    perf_col1, perf_col2, perf_col3, perf_col4, perf_col5 = st.columns(5)
    with perf_col1:
        st.metric("Accesses", total_step_accesses)
    with perf_col2:
        st.metric("Hits", st.session_state.step_hits)
    with perf_col3:
        st.metric("Misses", st.session_state.step_misses)
    with perf_col4:
        st.metric("Hit Ratio", f"{step_hit_ratio:.1f}%")
    with perf_col5:
        st.metric("Miss Ratio", f"{step_miss_ratio:.1f}%")
    
    # Display details of the *most recent* step processed
    if st.session_state.step_index > 0:
        st.subheader("Current Step Details")
        current_step = st.session_state.step_log[-1]
        
        if current_step['Result'] == 'HIT':
            st.success(f"**Step {current_step['Step']}:** Address {current_step['Address']} → **HIT** ✓")
        else:
            st.error(f"**Step {current_step['Step']}:** Address {current_step['Address']} → **MISS** ✗")
        
        detail_col1, detail_col2, detail_col3, detail_col4 = st.columns(4)
        with detail_col1:
            st.metric("Block Address", current_step['Block Addr'])
        with detail_col2:
            st.metric("Tag", current_step['Tag'])
        with detail_col3:
            st.metric("Set Index", current_step['Set'])
        with detail_col4:
            st.metric("Offset", current_step['Offset'])
        
        st.info(f"**Details:** {current_step['Details']}")
    
    # Display the history of all steps taken
    if len(st.session_state.step_log) > 0:
        st.subheader("Simulation History")
        step_log_df = pd.DataFrame(st.session_state.step_log)
        st.dataframe(step_log_df, use_container_width=True, hide_index=True)
    
    # Display the current state of the cache
    st.subheader("Current Cache State")
    cache_display = []
    for set_idx in range(config['num_sets']):
        for block_idx, block in enumerate(st.session_state.step_cache[set_idx]):
            cache_display.append({
                'Set': set_idx,
                'Block': block_idx,
                'Valid': block['valid'],
                'Tag': block['tag'] if block['valid'] == 1 else '-',
                'LRU Counter': block['lru_counter'] if block['valid'] == 1 else '-'
            })
    
    cache_state_df = pd.DataFrame(cache_display)
    st.dataframe(cache_state_df, use_container_width=True, hide_index=True)

# --- Comparison Mode UI Display ---
if comparison_mode and len(st.session_state.comparison_results) > 0:
    st.divider()
    st.header("Comparison Results")
    
    comparison_df = pd.DataFrame(st.session_state.comparison_results)
    
    st.subheader("Configuration Comparison Table")
    # Display the table of all compared configurations
    st.dataframe(comparison_df, use_container_width=True, hide_index=True)
    
    st.subheader("Performance Comparison Charts")
    
    comp_col1, comp_col2 = st.columns(2)
    
    with comp_col1:
        st.markdown("**Hit Ratio Comparison**")
        hit_chart_data = pd.DataFrame({
            'Configuration': comparison_df['config_name'],
            'Hit Ratio (%)': comparison_df['hit_ratio']
        })
        st.bar_chart(hit_chart_data, x='Configuration', y='Hit Ratio (%)', use_container_width=True)
    
    with comp_col2:
        st.markdown("**Miss Ratio Comparison**")
        miss_chart_data = pd.DataFrame({
            'Configuration': comparison_df['config_name'],
            'Miss Ratio (%)': comparison_df['miss_ratio']
        })
        st.bar_chart(miss_chart_data, x='Configuration', y='Miss Ratio (%)', use_container_width=True)
    
    # Download button for comparison results
    csv_comparison = comparison_df.to_csv(index=False)
    st.download_button(
        label="Download Comparison Results as CSV",
        data=csv_comparison,
        file_name="cache_comparison_results.csv",
        mime="text/csv"
    )