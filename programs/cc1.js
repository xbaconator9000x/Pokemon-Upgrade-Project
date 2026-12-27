
var makeTool = (() => {
  var _scriptName = typeof document != 'undefined' ? document.currentScript?.src : undefined;
  if (typeof __filename != 'undefined') _scriptName = _scriptName || __filename;
  return (
function(moduleArg = {}) {
  var moduleRtn;

// include: shell.js
// The Module object: Our interface to the outside world. We import
// and export values on it. There are various ways Module can be used:
// 1. Not defined. We create it here
// 2. A function parameter, function(moduleArg) => Promise<Module>
// 3. pre-run appended it, var Module = {}; ..generated code..
// 4. External script tag defines var Module.
// We need to check if Module already exists (e.g. case 3 above).
// Substitution will be replaced with actual code on later stage of the build,
// this way Closure Compiler will not mangle it (e.g. case 4. above).
// Note that if you want to run closure, and also to use Module
// after the generated code, you will need to define   var Module = {};
// before the code. Then that object will be used in the code, and you
// can continue to use Module afterwards as well.
var Module = moduleArg;

// Set up the promise that indicates the Module is initialized
var readyPromiseResolve, readyPromiseReject;
var readyPromise = new Promise((resolve, reject) => {
  readyPromiseResolve = resolve;
  readyPromiseReject = reject;
});
["_memory","___indirect_function_table","__Z20verify_gimple_in_cfgP8functionbb","__Z20verify_gimple_in_seqP6gimpleb","__Z12debug_c_treeP9tree_node","__Z21debug_print_page_listi","__Z21debug_bitmap_elt_fileP8_IO_FILEPK14bitmap_element","__Z17debug_bitmap_fileP8_IO_FILEPK11bitmap_head","__Z12debug_bitmapPK11bitmap_head","__Z12bitmap_printP8_IO_FILEPK11bitmap_headPKcS5_","__Z5debugRK11bitmap_head","__Z5debugPK11bitmap_head","__Z5debugRK11auto_bitmap","__Z5debugPK11auto_bitmap","__Z5debugR8edge_def","__Z5debugP8edge_def","__Z5debugR3vecIP8edge_def7va_heap6vl_ptrE","__Z5debugP3vecIP8edge_def7va_heap6vl_ptrE","__Z5debugR3vecIP8edge_def5va_gc8vl_embedE","__Z5debugP3vecIP8edge_def5va_gc8vl_embedE","__Z5debugR8hash_setIP8edge_defLb0E19default_hash_traitsIS1_EE","__Z5debugP8hash_setIP8edge_defLb0E19default_hash_traitsIS1_EE","__Z8debug_bbP15basic_block_def","__Z8debug_bbP15basic_block_def9dump_flag","__Z10debug_bb_ni","__Z10debug_bb_ni9dump_flag","__Z15print_edge_listP8_IO_FILEP9edge_list","__Z16verify_edge_listP8_IO_FILEP9edge_list","__Z16verify_flow_infov","__Z10debug_treeP9tree_node","__Z5debugR15basic_block_def","__Z5debugP15basic_block_def","__Z5debugR3vecIP15basic_block_def7va_heap6vl_ptrE","__Z5debugP3vecIP15basic_block_def7va_heap6vl_ptrE","__Z5debugR3vecIP15basic_block_def5va_gc8vl_embedE","__Z5debugP3vecIP15basic_block_def5va_gc8vl_embedE","__Z5debugR8hash_setIP15basic_block_defLb0E19default_hash_traitsIS1_EE","__Z5debugP8hash_setIP15basic_block_defLb0E19default_hash_traitsIS1_EE","__Z15debug_flow_infov","__Z21verify_loop_structurev","__Z17verify_dominators13cdi_direction","__Z17verify_insn_chainv","__Z9debug_rtxPK7rtx_def","__ZN12symbol_table5debugEv","__ZN11symtab_node5debugEv","__ZN11symtab_node11verify_baseEv","__ZN11symtab_node6verifyEv","__ZN11cgraph_node11verify_nodeEv","__ZN11symtab_node19verify_symtab_nodesEv","__Z36ipa_verify_edge_has_no_modificationsP11cgraph_edge","__ZN11cgraph_edge5debugEv","__ZN11cgraph_node5debugEv","__Z17debug_gimple_stmtP6gimple","__ZN11cgraph_node19verify_cgraph_nodesEv","__Z18dump_combine_statsP8_IO_FILE","__Z10dump_classP9table_elt","__Z13vcg_print_ddgP8_IO_FILEP3ddg","__Z12debug_regsetP11bitmap_head","__Z13df_insn_debugP8rtx_insnbP8_IO_FILE","__Z19df_insn_debug_regnoP8rtx_insnP8_IO_FILE","__Z14df_regno_debugjP8_IO_FILE","__Z12df_ref_debugP8df_ref_dP8_IO_FILE","__Z13debug_df_insnP8rtx_insn","__Z12debug_df_regP7rtx_def","__Z14debug_df_regnoj","__Z12debug_df_refP8df_ref_d","__Z14debug_df_defnoj","__Z14debug_df_usenoj","__Z14debug_df_chainP7df_link","__Z20debug_dominance_info13cdi_direction","__Z20debug_dominance_tree13cdi_directionP15basic_block_def","__Z10verify_dieP10die_struct","__Z21debug_dwarf_loc_descrP17dw_loc_descr_node","__Z15debug_dwarf_dieP10die_struct","__Z5debugR10die_struct","__Z5debugP10die_struct","__Z11debug_dwarfv","__Z18debug_generic_stmtP9tree_node","__Z11verify_typePK9tree_node","__Z18verify_rtl_sharingv","__Z14verify_eh_treeP8function","__Z13debug_eh_treeP8function","__Z28debug_find_var_in_block_treeP9tree_nodeS0_","__Z5debugR6gimple","__Z5debugP6gimple","__Z16debug_gimple_seqP6gimple","__Z5debugR8gori_map","__Z17debug_seed_rangerR13gimple_ranger","__Z12debug_rangerv","__Z12debug_rangerRK3vecIP15basic_block_def7va_heap6vl_ptrE","__Z19debug_mapping_groupP17omp_mapping_group","__Z18debug_generic_exprP9tree_node","__Z15print_graph_cfgP8_IO_FILEP8function","__Z15print_graph_cfgP8_IO_FILEP8function9dump_flag","__ZN21ipa_argagg_value_list5debugEv","__Z29ipcp_verify_propagated_valuesv","__Z29ipcp_val_agg_replacement_ok_pP3vecI16ipa_argagg_value5va_gc8vl_embedEixP9tree_node","__Z29ipcp_val_agg_replacement_ok_pP3vecI16ipa_argagg_value5va_gc8vl_embedEix28ipa_polymorphic_call_context","__Z19debug_tree_odr_nameP9tree_nodeb","__Z20ipa_debug_fn_summaryP11cgraph_node","__ZNK28ipa_polymorphic_call_context5debugEv","__ZNK13ipa_predicate5debugEP3vecI9condition5va_gc8vl_embedE","__ZN7ipa_icf8sem_item4dumpEv","__Z5debugR16ira_allocno_copy","__Z5debugP16ira_allocno_copy","__Z5debugR11ira_allocno","__Z5debugP11ira_allocno","__Z18debug_hard_reg_set12HARD_REG_SET","__Z5debugR10live_range","__Z5debugP10live_range","__Z5debugR14lra_live_range","__Z5debugP14lra_live_range","__Z15debug_oacc_loopP9oacc_loop","__Z16debug_omp_regionP10omp_region","__Z21debug_all_omp_regionsv","__Z20debug_optab_libfuncsv","__Z10debug_passv","__Z30dump_data_dependence_relationsP8_IO_FILERK3vecIP24data_dependence_relation7va_heap6vl_ptrE","__Z15dump_propertiesP8_IO_FILEj","__Z16debug_propertiesj","__Z10verify_ssabb","__Z22verify_loop_closed_ssabP4loop","__Z19dump_active_pluginsP8_IO_FILE","__Z20debug_active_pluginsv","__Z5debugRK7rtx_def","__Z5debugPK7rtx_def","__Z5debugR3vecIP7rtx_def7va_heap6vl_ptrE","__Z5debugP3vecIP7rtx_def7va_heap6vl_ptrE","__Z5debugR3vecIP7rtx_def5va_gc8vl_embedE","__Z5debugP3vecIP7rtx_def5va_gc8vl_embedE","__Z5debugR3vecIP8rtx_insn7va_heap6vl_ptrE","__Z5debugP3vecIP8rtx_insn7va_heap6vl_ptrE","__Z5debugR3vecIP8rtx_insn5va_gc8vl_embedE","__Z5debugP3vecIP8rtx_insn5va_gc8vl_embedE","__Z5debugR8hash_setIP7rtx_defLb0E19default_hash_traitsIS1_EE","__Z5debugP8hash_setIP7rtx_defLb0E19default_hash_traitsIS1_EE","__Z5debugR8hash_setIP8rtx_insnLb0E19default_hash_traitsIS1_EE","__Z5debugP8hash_setIP8rtx_insnLb0E19default_hash_traitsIS1_EE","__Z14debug_rtx_listPK8rtx_insni","__Z15debug_rtx_rangePK8rtx_insnS1_","__Z14debug_rtx_findPK8rtx_insni","_debug_rtx_count","__Z15debug_insn_slimPK8rtx_insn","__Z14debug_rtl_slimPK8rtx_insnS1_ii","__Z13debug_bb_slimP15basic_block_def","__Z15debug_bb_n_slimi","__Z9debug_rawRK9tree_node","__Z9debug_rawPK9tree_node","__Z5debugRK9tree_node","__Z5debugPK9tree_node","__Z10debug_headRK9tree_node","__Z10debug_headPK9tree_node","__Z10debug_bodyRK9tree_node","__Z10debug_bodyPK9tree_node","__Z9debug_rawR3vecIP9tree_node5va_gc8vl_embedE","__Z9debug_rawP3vecIP9tree_node5va_gc8vl_embedE","__Z5debugR3vecIP9tree_node7va_heap6vl_ptrE","__Z5debugP3vecIP9tree_node7va_heap6vl_ptrE","__Z5debugR3vecIP9tree_node5va_gc8vl_embedE","__Z5debugP3vecIP9tree_node5va_gc8vl_embedE","__Z5debugR8hash_setIP9tree_nodeLb0E19default_hash_traitsIS1_EE","__Z5debugP8hash_setIP9tree_nodeLb0E19default_hash_traitsIS1_EE","__Z5debugRK10real_value","__Z16debug_value_dataP10value_data","__Z22debug_reload_to_streamP8_IO_FILE","__Z12debug_reloadv","__Z5debugPKN7rtl_ssa11access_infoE","__Z5debugPKN7rtl_ssa8def_nodeE","__Z5debugRKN7rtl_ssa7def_muxE","__Z5debugRKN7rtl_ssa10def_lookupE","__Z5debugPKN7rtl_ssa22ebb_call_clobbers_infoE","__Z5debugPKN7rtl_ssa7bb_infoE","__Z5debugPKN7rtl_ssa8ebb_infoE","__Z5debugRKN7rtl_ssa11insn_changeE","__Z5debugPKN7rtl_ssa13function_infoE","__Z5debugPKN7rtl_ssa9insn_infoE","__Z8debug_dsj","__Z13debug_regionsv","__Z12debug_regioni","__Z15debug_candidatei","__Z16debug_candidatesi","__Z22debug_rgn_dependenciesi","__Z25dump_rgn_dependencies_dotPKc","__Z14debug_insn_rtxP7rtx_def","__Z5debugR9vinsn_def","__Z5debugP9vinsn_def","__Z13debug_verboseR9vinsn_def","__Z13debug_verboseP9vinsn_def","__Z11debug_vinsnP9vinsn_def","__Z10debug_exprP5_expr","__Z5debugR5_expr","__Z5debugP5_expr","__Z13debug_verboseR5_expr","__Z13debug_verboseP5_expr","__Z10debug_insnP8rtx_insn","__Z12debug_av_setP10_list_node","__Z12debug_lv_setP11bitmap_head","__Z11debug_ilistP10_list_node","__Z11debug_blistP10_list_node","__Z20debug_mem_addr_valueP7rtx_def","__Z5debugRK5sreal","__Z5debugPK5sreal","__Z9debug_rliP20record_layout_info_s","__Z9debug_affP8aff_tree","__Z15debug_cfg_statsv","__Z17verify_histogramsv","__Z11verify_seseP15basic_block_defS0_P3vecIS0_7va_heap6vl_ptrE","__Z14debug_functionP9tree_node9dump_flag","__Z5debugR4loop","__Z5debugP4loop","__Z13debug_verboseR4loop","__Z13debug_verboseP4loop","__Z11debug_loopsi","__Z10debug_loopP4loopi","__Z14debug_loop_numji","__Z15verify_eh_edgesP6gimple","__Z23verify_eh_dispatch_edgeP12geh_dispatch","__Z5debugR3vecIP14data_reference7va_heap6vl_ptrE","__Z5debugP3vecIP14data_reference7va_heap6vl_ptrE","__Z21debug_data_references3vecIP14data_reference7va_heap6vl_ptrE","__Z20debug_data_referenceP14data_reference","__Z5debugR14data_reference","__Z5debugP14data_reference","__Z20dump_affine_functionP8_IO_FILE3vecIP9tree_node7va_heap6vl_ptrE","__Z22dump_conflict_functionP8_IO_FILEP17conflict_function","__Z14dump_subscriptP8_IO_FILEP9subscript","__Z22print_direction_vectorP8_IO_FILEPxi","__Z17print_dir_vectorsP8_IO_FILE3vecIPx7va_heap6vl_ptrEi","__Z19print_lambda_vectorP8_IO_FILEPxi","__Z18print_dist_vectorsP8_IO_FILE3vecIPx7va_heap6vl_ptrEi","__Z29dump_data_dependence_relationP8_IO_FILEPK24data_dependence_relation","__Z30debug_data_dependence_relationPK24data_dependence_relation","__Z5debugR3vecIP24data_dependence_relation7va_heap6vl_ptrE","__Z5debugP3vecIP24data_dependence_relation7va_heap6vl_ptrE","__Z31debug_data_dependence_relations3vecIP24data_dependence_relation7va_heap6vl_ptrE","__Z21dump_dist_dir_vectorsP8_IO_FILE3vecIP24data_dependence_relation7va_heap6vl_ptrE","__Z9dump_ddrsP8_IO_FILE3vecIP24data_dependence_relation7va_heap6vl_ptrE","__Z10debug_ddrs3vecIP24data_dependence_relation7va_heap6vl_ptrE","__Z14debug_variableP9tree_node","__Z15debug_dfa_statsv","__Z15debug_find_treeP9tree_nodeS0_","__Z14debug_decl_setP11bitmap_head","__Z16debug_defs_stacki","__Z14debug_currdefsv","__Z14debug_tree_ssav","__Z20debug_tree_ssa_statsv","__Z15debug_var_infosv","__Z23debug_names_replaced_byP9tree_node","__Z16debug_update_ssav","__Z16debug_rdg_vertexP5graphi","__Z9debug_rdgP5graph","__Z7dot_rdgP5graph","__Z20debug_rdg_partitionsRK3vecIP9partition7va_heap6vl_ptrE","__Z16debug_tree_chainP9tree_node","__Z24verify_sra_access_forestP6access","__Z29verify_all_sra_access_forestsv","__Z16debug_alias_infov","__Z5debugR11pt_solution","__Z5debugP11pt_solution","__Z24debug_points_to_info_forP9tree_node","__Z19debug_lattice_value16ccp_prop_value_t","__Z17debug_scope_blockP9tree_node9dump_flag","__Z18debug_scope_blocks9dump_flag","__Z5debugR8_var_map","__Z5debugP8_var_map","__Z5debugR16tree_live_info_d","__Z5debugP16tree_live_info_d","__ZN16operands_scanner19verify_ssa_operandsEv","__Z19verify_ssa_operandsP8functionP6gimple","__Z16verify_imm_linksP8_IO_FILEP9tree_node","__Z20debug_immediate_usesv","__Z24debug_immediate_uses_forP9tree_node","__Z14debug_pre_exprP10pre_expr_d","__Z16debug_bitmap_setP10bitmap_set","__Z21debug_bitmap_sets_forP15basic_block_def","__Z23debug_value_expressionsj","__Z17debug_range_entryP11range_entry","__Z16debug_ops_vector3vecIP13operand_entry7va_heap6vl_ptrE","__Z22debug_vn_reference_ops3vecI22vn_reference_op_struct7va_heap6vl_ptrE","__Z16dump_strlen_infoP8_IO_FILEP6gimpleP11range_query","__Z16debug_constraintP10constraint","__Z17debug_constraintsv","__Z22debug_constraint_graphv","__Z22debug_solution_for_varj","__Z23debug_sa_points_to_infov","__Z13debug_varinfoP13variable_info","__Z12debug_varmapv","__Z15debug_same_succv","__Z13debug_clusterP10bb_cluster","__Z9debug_terP8_IO_FILEP15temp_expr_table","__Z5debugRK3vecIP15basic_block_def7va_heap6vl_ptrE","__Z5debugRK3vecIP16jump_thread_edge7va_heap6vl_ptrE","__Z5debugPK3vecIP16jump_thread_edge7va_heap6vl_ptrE","__Z18verify_jump_threadPP15basic_block_defj","__Z24verify_ssaname_freelistsP8function","__Z5debugP9_slp_tree","__Z12dot_slp_treePKcP9_slp_tree","__Z5debugRK11Value_Range","__Z5debugPK6vrange","__Z5debugRK6vrange","__Z5debugPK9int_rangeILj1EE","__Z5debugRK9int_rangeILj1EE","__Z5debugRK19irange_storage_slot","__Z8debug_dvPv","__ZN12varpool_node5debugEv","__ZN12varpool_node13debug_varpoolEv","__Z5debugRK16generic_wide_intI16wide_int_storageE","__Z5debugPK16generic_wide_intI16wide_int_storageE","__Z5debugRK16generic_wide_intI22fixed_wide_int_storageILi576EEE","__Z5debugPK16generic_wide_intI22fixed_wide_int_storageILi576EEE","__ZNK3ana12call_details4dumpEb","__ZNK3ana12call_summary4dumpERKNS_15extrinsic_stateEb","__ZNK3ana19call_summary_replay4dumpEb","__ZNK3ana13checker_event5debugEv","__ZNK3ana12checker_path5debugEv","__ZNK3ana5range4dumpEv","__ZNK3ana14bounded_ranges4dumpEb","__ZNK3ana18constraint_manager4dumpEv","__ZN3ana5debugERKNS_18constraint_managerE","__ZNK3ana14one_way_id_mapINS_14equiv_class_idEE4dumpEv","__ZNK3ana13exploded_node4dumpERKNS_15extrinsic_stateE","__ZNK3ana29strongly_connected_components4dumpEv","__ZNK3ana13exploded_path4dumpEPKNS_15extrinsic_stateE","__ZNK3ana14exploded_graph17get_node_by_indexEi","__ZNK3ana13program_state4dumpERKNS_15extrinsic_stateEb","__ZNK3ana12region_model4dumpEb","__ZNK3ana13program_point4dumpEv","__ZNK3ana15extrinsic_state4dumpEv","__ZNK3ana12sm_state_map4dumpEb","__ZNK3ana6region4dumpEb","__ZNK3ana6region8get_descEb","__ZNK3ana6region15is_named_decl_pEPKc","__ZNK3ana13record_layout4dumpEv","__ZNK3ana19region_to_value_map4dumpEb","__ZNK3ana12region_model5debugEv","__ZNK3ana12model_merger4dumpEb","__Z5debugRKN3ana12region_modelE","__ZNK3ana17reachable_regions4dumpEv","__ZNK3ana13uncertainty_t4dumpEb","__ZNK3ana11binding_key4dumpEb","__ZNK3ana9bit_range4dumpEv","__ZNK3ana10byte_range4dumpEv","__ZNK3ana11binding_map4dumpEb","__ZNK3ana15binding_cluster4dumpEb","__ZNK3ana5store4dumpEb","__ZNK3ana9superedge4dumpEv","__ZNK3ana6svalue4dumpEb","__Z5debugP15diagnostic_path","__Z9debug_rawR17simple_bitmap_def","__Z9debug_rawP17simple_bitmap_def","__Z12debug_bitmapPK17simple_bitmap_def","__Z5debugR17simple_bitmap_def","__Z5debugP17simple_bitmap_def","_main","onRuntimeInitialized"].forEach((prop) => {
  if (!Object.getOwnPropertyDescriptor(readyPromise, prop)) {
    Object.defineProperty(readyPromise, prop, {
      get: () => abort('You are getting ' + prop + ' on the Promise object, instead of the instance. Use .then() to get called back with the instance, see the MODULARIZE docs in src/settings.js'),
      set: () => abort('You are setting ' + prop + ' on the Promise object, instead of the instance. Use .then() to get called back with the instance, see the MODULARIZE docs in src/settings.js'),
    });
  }
});

// Determine the runtime environment we are in. You can customize this by
// setting the ENVIRONMENT setting at compile time (see settings.js).

// Attempt to auto-detect the environment
var ENVIRONMENT_IS_WEB = typeof window == 'object';
var ENVIRONMENT_IS_WORKER = typeof WorkerGlobalScope != 'undefined';
// N.b. Electron.js environment is simultaneously a NODE-environment, but
// also a web environment.
var ENVIRONMENT_IS_NODE = typeof process == 'object' && typeof process.versions == 'object' && typeof process.versions.node == 'string' && process.type != 'renderer';
var ENVIRONMENT_IS_SHELL = !ENVIRONMENT_IS_WEB && !ENVIRONMENT_IS_NODE && !ENVIRONMENT_IS_WORKER;

if (ENVIRONMENT_IS_NODE) {
  // `require()` is no-op in an ESM module, use `createRequire()` to construct
  // the require()` function.  This is only necessary for multi-environment
  // builds, `-sENVIRONMENT=node` emits a static import declaration instead.
  // TODO: Swap all `require()`'s with `import()`'s?

}

// --pre-jses are emitted after the Module integration code, so that they can
// refer to Module (if they choose; they can also define Module)


// Sometimes an existing Module object exists with properties
// meant to overwrite the default module functionality. Here
// we collect those properties and reapply _after_ we configure
// the current environment's defaults to avoid having to be so
// defensive during initialization.
var moduleOverrides = Object.assign({}, Module);

var arguments_ = [];
var thisProgram = './this.program';
var quit_ = (status, toThrow) => {
  throw toThrow;
};

// `/` should be present at the end if `scriptDirectory` is not empty
var scriptDirectory = '';
function locateFile(path) {
  if (Module['locateFile']) {
    return Module['locateFile'](path, scriptDirectory);
  }
  return scriptDirectory + path;
}

// Hooks that are implemented differently in different runtime environments.
var readAsync, readBinary;

if (ENVIRONMENT_IS_NODE) {
  if (typeof process == 'undefined' || !process.release || process.release.name !== 'node') throw new Error('not compiled for this environment (did you build to HTML and try to run it not on the web, or set ENVIRONMENT to something - like node - and run it someplace else - like on the web?)');

  var nodeVersion = process.versions.node;
  var numericVersion = nodeVersion.split('.').slice(0, 3);
  numericVersion = (numericVersion[0] * 10000) + (numericVersion[1] * 100) + (numericVersion[2].split('-')[0] * 1);
  var minVersion = 160000;
  if (numericVersion < 160000) {
    throw new Error('This emscripten-generated code requires node v16.0.0 (detected v' + nodeVersion + ')');
  }

  // These modules will usually be used on Node.js. Load them eagerly to avoid
  // the complexity of lazy-loading.
  var fs = require('fs');
  var nodePath = require('path');

  scriptDirectory = __dirname + '/';

// include: node_shell_read.js
readBinary = (filename) => {
  // We need to re-wrap `file://` strings to URLs.
  filename = isFileURI(filename) ? new URL(filename) : filename;
  var ret = fs.readFileSync(filename);
  assert(Buffer.isBuffer(ret));
  return ret;
};

readAsync = async (filename, binary = true) => {
  // See the comment in the `readBinary` function.
  filename = isFileURI(filename) ? new URL(filename) : filename;
  var ret = fs.readFileSync(filename, binary ? undefined : 'utf8');
  assert(binary ? Buffer.isBuffer(ret) : typeof ret == 'string');
  return ret;
};
// end include: node_shell_read.js
  if (!Module['thisProgram'] && process.argv.length > 1) {
    thisProgram = process.argv[1].replace(/\\/g, '/');
  }

  arguments_ = process.argv.slice(2);

  // MODULARIZE will export the module in the proper place outside, we don't need to export here

  quit_ = (status, toThrow) => {
    process.exitCode = status;
    throw toThrow;
  };

} else
if (ENVIRONMENT_IS_SHELL) {

  if ((typeof process == 'object' && typeof require === 'function') || typeof window == 'object' || typeof WorkerGlobalScope != 'undefined') throw new Error('not compiled for this environment (did you build to HTML and try to run it not on the web, or set ENVIRONMENT to something - like node - and run it someplace else - like on the web?)');

} else

// Note that this includes Node.js workers when relevant (pthreads is enabled).
// Node.js workers are detected as a combination of ENVIRONMENT_IS_WORKER and
// ENVIRONMENT_IS_NODE.
if (ENVIRONMENT_IS_WEB || ENVIRONMENT_IS_WORKER) {
  if (ENVIRONMENT_IS_WORKER) { // Check worker, not web, since window could be polyfilled
    scriptDirectory = self.location.href;
  } else if (typeof document != 'undefined' && document.currentScript) { // web
    scriptDirectory = document.currentScript.src;
  }
  // When MODULARIZE, this JS may be executed later, after document.currentScript
  // is gone, so we saved it, and we use it here instead of any other info.
  if (_scriptName) {
    scriptDirectory = _scriptName;
  }
  // blob urls look like blob:http://site.com/etc/etc and we cannot infer anything from them.
  // otherwise, slice off the final part of the url to find the script directory.
  // if scriptDirectory does not contain a slash, lastIndexOf will return -1,
  // and scriptDirectory will correctly be replaced with an empty string.
  // If scriptDirectory contains a query (starting with ?) or a fragment (starting with #),
  // they are removed because they could contain a slash.
  if (scriptDirectory.startsWith('blob:')) {
    scriptDirectory = '';
  } else {
    scriptDirectory = scriptDirectory.substr(0, scriptDirectory.replace(/[?#].*/, '').lastIndexOf('/')+1);
  }

  if (!(typeof window == 'object' || typeof WorkerGlobalScope != 'undefined')) throw new Error('not compiled for this environment (did you build to HTML and try to run it not on the web, or set ENVIRONMENT to something - like node - and run it someplace else - like on the web?)');

  {
// include: web_or_worker_shell_read.js
if (ENVIRONMENT_IS_WORKER) {
    readBinary = (url) => {
      var xhr = new XMLHttpRequest();
      xhr.open('GET', url, false);
      xhr.responseType = 'arraybuffer';
      xhr.send(null);
      return new Uint8Array(/** @type{!ArrayBuffer} */(xhr.response));
    };
  }

  readAsync = async (url) => {
    assert(!isFileURI(url), "readAsync does not work with file:// URLs");
    var response = await fetch(url, { credentials: 'same-origin' });
    if (response.ok) {
      return response.arrayBuffer();
    }
    throw new Error(response.status + ' : ' + response.url);
  };
// end include: web_or_worker_shell_read.js
  }
} else
{
  throw new Error('environment detection error');
}

var out = Module['print'] || console.log.bind(console);
var err = Module['printErr'] || console.error.bind(console);

// Merge back in the overrides
Object.assign(Module, moduleOverrides);
// Free the object hierarchy contained in the overrides, this lets the GC
// reclaim data used.
moduleOverrides = null;
checkIncomingModuleAPI();

// Emit code to handle expected values on the Module object. This applies Module.x
// to the proper local x. This has two benefits: first, we only emit it if it is
// expected to arrive, and second, by using a local everywhere else that can be
// minified.

if (Module['arguments']) arguments_ = Module['arguments'];legacyModuleProp('arguments', 'arguments_');

if (Module['thisProgram']) thisProgram = Module['thisProgram'];legacyModuleProp('thisProgram', 'thisProgram');

// perform assertions in shell.js after we set up out() and err(), as otherwise if an assertion fails it cannot print the message
// Assertions on removed incoming Module JS APIs.
assert(typeof Module['memoryInitializerPrefixURL'] == 'undefined', 'Module.memoryInitializerPrefixURL option was removed, use Module.locateFile instead');
assert(typeof Module['pthreadMainPrefixURL'] == 'undefined', 'Module.pthreadMainPrefixURL option was removed, use Module.locateFile instead');
assert(typeof Module['cdInitializerPrefixURL'] == 'undefined', 'Module.cdInitializerPrefixURL option was removed, use Module.locateFile instead');
assert(typeof Module['filePackagePrefixURL'] == 'undefined', 'Module.filePackagePrefixURL option was removed, use Module.locateFile instead');
assert(typeof Module['read'] == 'undefined', 'Module.read option was removed');
assert(typeof Module['readAsync'] == 'undefined', 'Module.readAsync option was removed (modify readAsync in JS)');
assert(typeof Module['readBinary'] == 'undefined', 'Module.readBinary option was removed (modify readBinary in JS)');
assert(typeof Module['setWindowTitle'] == 'undefined', 'Module.setWindowTitle option was removed (modify emscripten_set_window_title in JS)');
assert(typeof Module['TOTAL_MEMORY'] == 'undefined', 'Module.TOTAL_MEMORY has been renamed Module.INITIAL_MEMORY');
legacyModuleProp('asm', 'wasmExports');
legacyModuleProp('readAsync', 'readAsync');
legacyModuleProp('readBinary', 'readBinary');
legacyModuleProp('setWindowTitle', 'setWindowTitle');
var IDBFS = 'IDBFS is no longer included by default; build with -lidbfs.js';
var PROXYFS = 'PROXYFS is no longer included by default; build with -lproxyfs.js';
var WORKERFS = 'WORKERFS is no longer included by default; build with -lworkerfs.js';
var FETCHFS = 'FETCHFS is no longer included by default; build with -lfetchfs.js';
var ICASEFS = 'ICASEFS is no longer included by default; build with -licasefs.js';
var JSFILEFS = 'JSFILEFS is no longer included by default; build with -ljsfilefs.js';
var OPFS = 'OPFS is no longer included by default; build with -lopfs.js';

var NODEFS = 'NODEFS is no longer included by default; build with -lnodefs.js';

assert(!ENVIRONMENT_IS_SHELL, 'shell environment detected but not enabled at build time.  Add `shell` to `-sENVIRONMENT` to enable.');

// end include: shell.js

// include: preamble.js
// === Preamble library stuff ===

// Documentation for the public APIs defined in this file must be updated in:
//    site/source/docs/api_reference/preamble.js.rst
// A prebuilt local version of the documentation is available at:
//    site/build/text/docs/api_reference/preamble.js.txt
// You can also build docs locally as HTML or other formats in site/
// An online HTML version (which may be of a different version of Emscripten)
//    is up at http://kripken.github.io/emscripten-site/docs/api_reference/preamble.js.html

var wasmBinary = Module['wasmBinary'];legacyModuleProp('wasmBinary', 'wasmBinary');

if (typeof WebAssembly != 'object') {
  err('no native wasm support detected');
}

// include: base64Utils.js
// Converts a string of base64 into a byte array (Uint8Array).
function intArrayFromBase64(s) {
  if (typeof ENVIRONMENT_IS_NODE != 'undefined' && ENVIRONMENT_IS_NODE) {
    var buf = Buffer.from(s, 'base64');
    return new Uint8Array(buf.buffer, buf.byteOffset, buf.length);
  }

  var decoded = atob(s);
  var bytes = new Uint8Array(decoded.length);
  for (var i = 0 ; i < decoded.length ; ++i) {
    bytes[i] = decoded.charCodeAt(i);
  }
  return bytes;
}

// If filename is a base64 data URI, parses and returns data (Buffer on node,
// Uint8Array otherwise). If filename is not a base64 data URI, returns undefined.
function tryParseAsDataURI(filename) {
  if (!isDataURI(filename)) {
    return;
  }

  return intArrayFromBase64(filename.slice(dataURIPrefix.length));
}
// end include: base64Utils.js
// Wasm globals

var wasmMemory;

//========================================
// Runtime essentials
//========================================

// whether we are quitting the application. no code should run after this.
// set in exit() and abort()
var ABORT = false;

// set by exit() and abort().  Passed to 'onExit' handler.
// NOTE: This is also used as the process return code code in shell environments
// but only when noExitRuntime is false.
var EXITSTATUS;

// In STRICT mode, we only define assert() when ASSERTIONS is set.  i.e. we
// don't define it at all in release modes.  This matches the behaviour of
// MINIMAL_RUNTIME.
// TODO(sbc): Make this the default even without STRICT enabled.
/** @type {function(*, string=)} */
function assert(condition, text) {
  if (!condition) {
    abort('Assertion failed' + (text ? ': ' + text : ''));
  }
}

// We used to include malloc/free by default in the past. Show a helpful error in
// builds with assertions.
function _malloc() {
  abort('malloc() called but not included in the build - add `_malloc` to EXPORTED_FUNCTIONS');
}
function _free() {
  // Show a helpful error since we used to include free by default in the past.
  abort('free() called but not included in the build - add `_free` to EXPORTED_FUNCTIONS');
}

// Memory management

var HEAP,
/** @type {!Int8Array} */
  HEAP8,
/** @type {!Uint8Array} */
  HEAPU8,
/** @type {!Int16Array} */
  HEAP16,
/** @type {!Uint16Array} */
  HEAPU16,
/** @type {!Int32Array} */
  HEAP32,
/** @type {!Uint32Array} */
  HEAPU32,
/** @type {!Float32Array} */
  HEAPF32,
/** @type {!Float64Array} */
  HEAPF64;

// include: runtime_shared.js
function updateMemoryViews() {
  var b = wasmMemory.buffer;
  Module['HEAP8'] = HEAP8 = new Int8Array(b);
  Module['HEAP16'] = HEAP16 = new Int16Array(b);
  Module['HEAPU8'] = HEAPU8 = new Uint8Array(b);
  Module['HEAPU16'] = HEAPU16 = new Uint16Array(b);
  Module['HEAP32'] = HEAP32 = new Int32Array(b);
  Module['HEAPU32'] = HEAPU32 = new Uint32Array(b);
  Module['HEAPF32'] = HEAPF32 = new Float32Array(b);
  Module['HEAPF64'] = HEAPF64 = new Float64Array(b);
}

// end include: runtime_shared.js
assert(!Module['STACK_SIZE'], 'STACK_SIZE can no longer be set at runtime.  Use -sSTACK_SIZE at link time')

assert(typeof Int32Array != 'undefined' && typeof Float64Array !== 'undefined' && Int32Array.prototype.subarray != undefined && Int32Array.prototype.set != undefined,
       'JS engine does not provide full typed array support');

// If memory is defined in wasm, the user can't provide it, or set INITIAL_MEMORY
assert(!Module['wasmMemory'], 'Use of `wasmMemory` detected.  Use -sIMPORTED_MEMORY to define wasmMemory externally');
assert(!Module['INITIAL_MEMORY'], 'Detected runtime INITIAL_MEMORY setting.  Use -sIMPORTED_MEMORY to define wasmMemory dynamically');

// include: runtime_stack_check.js
// Initializes the stack cookie. Called at the startup of main and at the startup of each thread in pthreads mode.
function writeStackCookie() {
  var max = _emscripten_stack_get_end();
  assert((max & 3) == 0);
  // If the stack ends at address zero we write our cookies 4 bytes into the
  // stack.  This prevents interference with SAFE_HEAP and ASAN which also
  // monitor writes to address zero.
  if (max == 0) {
    max += 4;
  }
  // The stack grow downwards towards _emscripten_stack_get_end.
  // We write cookies to the final two words in the stack and detect if they are
  // ever overwritten.
  HEAPU32[((max)>>2)] = 0x02135467;
  HEAPU32[(((max)+(4))>>2)] = 0x89BACDFE;
  // Also test the global address 0 for integrity.
  HEAPU32[((0)>>2)] = 1668509029;
}

function checkStackCookie() {
  if (ABORT) return;
  var max = _emscripten_stack_get_end();
  // See writeStackCookie().
  if (max == 0) {
    max += 4;
  }
  var cookie1 = HEAPU32[((max)>>2)];
  var cookie2 = HEAPU32[(((max)+(4))>>2)];
  if (cookie1 != 0x02135467 || cookie2 != 0x89BACDFE) {
    abort(`Stack overflow! Stack cookie has been overwritten at ${ptrToString(max)}, expected hex dwords 0x89BACDFE and 0x2135467, but received ${ptrToString(cookie2)} ${ptrToString(cookie1)}`);
  }
  // Also test the global address 0 for integrity.
  if (HEAPU32[((0)>>2)] != 0x63736d65 /* 'emsc' */) {
    abort('Runtime error: The application has corrupted its heap memory area (address zero)!');
  }
}
// end include: runtime_stack_check.js
var __ATPRERUN__  = []; // functions called before the runtime is initialized
var __ATINIT__    = []; // functions called during startup
var __ATMAIN__    = []; // functions called when main() is to be run
var __ATEXIT__    = []; // functions called during shutdown
var __ATPOSTRUN__ = []; // functions called after the main() is called

var runtimeInitialized = false;

var runtimeExited = false;

function preRun() {
  if (Module['preRun']) {
    if (typeof Module['preRun'] == 'function') Module['preRun'] = [Module['preRun']];
    while (Module['preRun'].length) {
      addOnPreRun(Module['preRun'].shift());
    }
  }
  callRuntimeCallbacks(__ATPRERUN__);
}

function initRuntime() {
  assert(!runtimeInitialized);
  runtimeInitialized = true;

  checkStackCookie();

  
if (!Module['noFSInit'] && !FS.initialized)
  FS.init();
FS.ignorePermissions = false;

TTY.init();
  callRuntimeCallbacks(__ATINIT__);
}

function preMain() {
  checkStackCookie();
  
  callRuntimeCallbacks(__ATMAIN__);
}

function exitRuntime() {
  assert(!runtimeExited);
  checkStackCookie();
  ___funcs_on_exit(); // Native atexit() functions
  callRuntimeCallbacks(__ATEXIT__);
  FS.quit();
TTY.shutdown();
  runtimeExited = true;
}

function postRun() {
  checkStackCookie();

  if (Module['postRun']) {
    if (typeof Module['postRun'] == 'function') Module['postRun'] = [Module['postRun']];
    while (Module['postRun'].length) {
      addOnPostRun(Module['postRun'].shift());
    }
  }

  callRuntimeCallbacks(__ATPOSTRUN__);
}

function addOnPreRun(cb) {
  __ATPRERUN__.unshift(cb);
}

function addOnInit(cb) {
  __ATINIT__.unshift(cb);
}

function addOnPreMain(cb) {
  __ATMAIN__.unshift(cb);
}

function addOnExit(cb) {
  __ATEXIT__.unshift(cb);
}

function addOnPostRun(cb) {
  __ATPOSTRUN__.unshift(cb);
}

// include: runtime_math.js
// https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/imul

// https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/fround

// https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/clz32

// https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Math/trunc

assert(Math.imul, 'This browser does not support Math.imul(), build with LEGACY_VM_SUPPORT or POLYFILL_OLD_MATH_FUNCTIONS to add in a polyfill');
assert(Math.fround, 'This browser does not support Math.fround(), build with LEGACY_VM_SUPPORT or POLYFILL_OLD_MATH_FUNCTIONS to add in a polyfill');
assert(Math.clz32, 'This browser does not support Math.clz32(), build with LEGACY_VM_SUPPORT or POLYFILL_OLD_MATH_FUNCTIONS to add in a polyfill');
assert(Math.trunc, 'This browser does not support Math.trunc(), build with LEGACY_VM_SUPPORT or POLYFILL_OLD_MATH_FUNCTIONS to add in a polyfill');
// end include: runtime_math.js
// A counter of dependencies for calling run(). If we need to
// do asynchronous work before running, increment this and
// decrement it. Incrementing must happen in a place like
// Module.preRun (used by emcc to add file preloading).
// Note that you can add dependencies in preRun, even though
// it happens right before run - run will be postponed until
// the dependencies are met.
var runDependencies = 0;
var dependenciesFulfilled = null; // overridden to take different actions when all run dependencies are fulfilled
var runDependencyTracking = {};
var runDependencyWatcher = null;

function getUniqueRunDependency(id) {
  var orig = id;
  while (1) {
    if (!runDependencyTracking[id]) return id;
    id = orig + Math.random();
  }
}

function addRunDependency(id) {
  runDependencies++;

  Module['monitorRunDependencies']?.(runDependencies);

  if (id) {
    assert(!runDependencyTracking[id]);
    runDependencyTracking[id] = 1;
    if (runDependencyWatcher === null && typeof setInterval != 'undefined') {
      // Check for missing dependencies every few seconds
      runDependencyWatcher = setInterval(() => {
        if (ABORT) {
          clearInterval(runDependencyWatcher);
          runDependencyWatcher = null;
          return;
        }
        var shown = false;
        for (var dep in runDependencyTracking) {
          if (!shown) {
            shown = true;
            err('still waiting on run dependencies:');
          }
          err(`dependency: ${dep}`);
        }
        if (shown) {
          err('(end of list)');
        }
      }, 10000);
    }
  } else {
    err('warning: run dependency added without ID');
  }
}

function removeRunDependency(id) {
  runDependencies--;

  Module['monitorRunDependencies']?.(runDependencies);

  if (id) {
    assert(runDependencyTracking[id]);
    delete runDependencyTracking[id];
  } else {
    err('warning: run dependency removed without ID');
  }
  if (runDependencies == 0) {
    if (runDependencyWatcher !== null) {
      clearInterval(runDependencyWatcher);
      runDependencyWatcher = null;
    }
    if (dependenciesFulfilled) {
      var callback = dependenciesFulfilled;
      dependenciesFulfilled = null;
      callback(); // can add another dependenciesFulfilled
    }
  }
}

/** @param {string|number=} what */
function abort(what) {
  Module['onAbort']?.(what);

  what = 'Aborted(' + what + ')';
  // TODO(sbc): Should we remove printing and leave it up to whoever
  // catches the exception?
  err(what);

  ABORT = true;

  // Use a wasm runtime error, because a JS error might be seen as a foreign
  // exception, which means we'd run destructors on it. We need the error to
  // simply make the program stop.
  // FIXME This approach does not work in Wasm EH because it currently does not assume
  // all RuntimeErrors are from traps; it decides whether a RuntimeError is from
  // a trap or not based on a hidden field within the object. So at the moment
  // we don't have a way of throwing a wasm trap from JS. TODO Make a JS API that
  // allows this in the wasm spec.

  // Suppress closure compiler warning here. Closure compiler's builtin extern
  // definition for WebAssembly.RuntimeError claims it takes no arguments even
  // though it can.
  // TODO(https://github.com/google/closure-compiler/pull/3913): Remove if/when upstream closure gets fixed.
  /** @suppress {checkTypes} */
  var e = new WebAssembly.RuntimeError(what);

  readyPromiseReject(e);
  // Throw the error whether or not MODULARIZE is set because abort is used
  // in code paths apart from instantiation where an exception is expected
  // to be thrown when abort is called.
  throw e;
}

// include: memoryprofiler.js
// end include: memoryprofiler.js
// include: URIUtils.js
// Prefix of data URIs emitted by SINGLE_FILE and related options.
var dataURIPrefix = 'data:application/octet-stream;base64,';

/**
 * Indicates whether filename is a base64 data URI.
 * @noinline
 */
var isDataURI = (filename) => filename.startsWith(dataURIPrefix);

/**
 * Indicates whether filename is delivered via file protocol (as opposed to http/https)
 * @noinline
 */
var isFileURI = (filename) => filename.startsWith('file://');
// end include: URIUtils.js
function createExportWrapper(name, nargs) {
  return (...args) => {
    assert(runtimeInitialized, `native function \`${name}\` called before runtime initialization`);
    assert(!runtimeExited, `native function \`${name}\` called after runtime exit (use NO_EXIT_RUNTIME to keep it alive after main() exits)`);
    var f = wasmExports[name];
    assert(f, `exported native function \`${name}\` not found`);
    // Only assert for too many arguments. Too few can be valid since the missing arguments will be zero filled.
    assert(args.length <= nargs, `native function \`${name}\` called with ${args.length} args but expects ${nargs}`);
    return f(...args);
  };
}

// include: runtime_exceptions.js
// end include: runtime_exceptions.js
function findWasmBinary() {
    var f = 'cc1.wasm';
    if (!isDataURI(f)) {
      return locateFile(f);
    }
    return f;
}

var wasmBinaryFile;

function getBinarySync(file) {
  if (file == wasmBinaryFile && wasmBinary) {
    return new Uint8Array(wasmBinary);
  }
  if (readBinary) {
    return readBinary(file);
  }
  throw 'both async and sync fetching of the wasm failed';
}

async function getWasmBinary(binaryFile) {
  // If we don't have the binary yet, load it asynchronously using readAsync.
  if (!wasmBinary
      ) {
    // Fetch the binary using readAsync
    try {
      var response = await readAsync(binaryFile);
      return new Uint8Array(response);
    } catch {
      // Fall back to getBinarySync below;
    }
  }

  // Otherwise, getBinarySync should be able to get it synchronously
  return getBinarySync(binaryFile);
}

async function instantiateArrayBuffer(binaryFile, imports) {
  try {
    var binary = await getWasmBinary(binaryFile);
    var instance = await WebAssembly.instantiate(binary, imports);
    return instance;
  } catch (reason) {
    err(`failed to asynchronously prepare wasm: ${reason}`);

    // Warn on some common problems.
    if (isFileURI(wasmBinaryFile)) {
      err(`warning: Loading from a file URI (${wasmBinaryFile}) is not supported in most browsers. See https://emscripten.org/docs/getting_started/FAQ.html#how-do-i-run-a-local-webserver-for-testing-why-does-my-program-stall-in-downloading-or-preparing`);
    }
    abort(reason);
  }
}

async function instantiateAsync(binary, binaryFile, imports) {
  if (!binary &&
      typeof WebAssembly.instantiateStreaming == 'function' &&
      !isDataURI(binaryFile) &&
      // Avoid instantiateStreaming() on Node.js environment for now, as while
      // Node.js v18.1.0 implements it, it does not have a full fetch()
      // implementation yet.
      //
      // Reference:
      //   https://github.com/emscripten-core/emscripten/pull/16917
      !ENVIRONMENT_IS_NODE &&
      typeof fetch == 'function') {
    try {
      var response = fetch(binaryFile, { credentials: 'same-origin' });
      var instantiationResult = await WebAssembly.instantiateStreaming(response, imports);
      return instantiationResult;
    } catch (reason) {
      // We expect the most common failure cause to be a bad MIME type for the binary,
      // in which case falling back to ArrayBuffer instantiation should work.
      err(`wasm streaming compile failed: ${reason}`);
      err('falling back to ArrayBuffer instantiation');
      // fall back of instantiateArrayBuffer below
    };
  }
  return instantiateArrayBuffer(binaryFile, imports);
}

function getWasmImports() {
  // prepare imports
  return {
    'env': wasmImports,
    'wasi_snapshot_preview1': wasmImports,
  }
}

// Create the wasm instance.
// Receives the wasm imports, returns the exports.
async function createWasm() {
  // Load the wasm module and create an instance of using native support in the JS engine.
  // handle a generated wasm instance, receiving its exports and
  // performing other necessary setup
  /** @param {WebAssembly.Module=} module*/
  function receiveInstance(instance, module) {
    wasmExports = instance.exports;

    

    wasmMemory = wasmExports['memory'];
    
    assert(wasmMemory, 'memory not found in wasm exports');
    updateMemoryViews();

    wasmTable = wasmExports['__indirect_function_table'];
    
    assert(wasmTable, 'table not found in wasm exports');

    addOnInit(wasmExports['__wasm_call_ctors']);

    removeRunDependency('wasm-instantiate');
    return wasmExports;
  }
  // wait for the pthread pool (if any)
  addRunDependency('wasm-instantiate');

  // Prefer streaming instantiation if available.
  // Async compilation can be confusing when an error on the page overwrites Module
  // (for example, if the order of elements is wrong, and the one defining Module is
  // later), so we save Module and check it later.
  var trueModule = Module;
  function receiveInstantiationResult(result) {
    // 'result' is a ResultObject object which has both the module and instance.
    // receiveInstance() will swap in the exports (to Module.asm) so they can be called
    assert(Module === trueModule, 'the Module object should not be replaced during async compilation - perhaps the order of HTML elements is wrong?');
    trueModule = null;
    // TODO: Due to Closure regression https://github.com/google/closure-compiler/issues/3193, the above line no longer optimizes out down to the following line.
    // When the regression is fixed, can restore the above PTHREADS-enabled path.
    receiveInstance(result['instance']);
  }

  var info = getWasmImports();

  // User shell pages can write their own Module.instantiateWasm = function(imports, successCallback) callback
  // to manually instantiate the Wasm module themselves. This allows pages to
  // run the instantiation parallel to any other async startup actions they are
  // performing.
  // Also pthreads and wasm workers initialize the wasm instance through this
  // path.
  if (Module['instantiateWasm']) {
    try {
      return Module['instantiateWasm'](info, receiveInstance);
    } catch(e) {
      err(`Module.instantiateWasm callback failed with error: ${e}`);
        // If instantiation fails, reject the module ready promise.
        readyPromiseReject(e);
    }
  }

  wasmBinaryFile ??= findWasmBinary();

  try {
    var result = await instantiateAsync(wasmBinary, wasmBinaryFile, info);
    receiveInstantiationResult(result);
    return result;
  } catch (e) {
    // If instantiation fails, reject the module ready promise.
    readyPromiseReject(e);
    return;
  }
}

// Globals used by JS i64 conversions (see makeSetValue)
var tempDouble;
var tempI64;

// include: runtime_debug.js
// Endianness check
(() => {
  var h16 = new Int16Array(1);
  var h8 = new Int8Array(h16.buffer);
  h16[0] = 0x6373;
  if (h8[0] !== 0x73 || h8[1] !== 0x63) throw 'Runtime error: expected the system to be little-endian! (Run with -sSUPPORT_BIG_ENDIAN to bypass)';
})();

if (Module['ENVIRONMENT']) {
  throw new Error('Module.ENVIRONMENT has been deprecated. To force the environment, use the ENVIRONMENT compile-time option (for example, -sENVIRONMENT=web or -sENVIRONMENT=node)');
}

function legacyModuleProp(prop, newName, incoming=true) {
  if (!Object.getOwnPropertyDescriptor(Module, prop)) {
    Object.defineProperty(Module, prop, {
      configurable: true,
      get() {
        let extra = incoming ? ' (the initial value can be provided on Module, but after startup the value is only looked for on a local variable of that name)' : '';
        abort(`\`Module.${prop}\` has been replaced by \`${newName}\`` + extra);

      }
    });
  }
}

function ignoredModuleProp(prop) {
  if (Object.getOwnPropertyDescriptor(Module, prop)) {
    abort(`\`Module.${prop}\` was supplied but \`${prop}\` not included in INCOMING_MODULE_JS_API`);
  }
}

// forcing the filesystem exports a few things by default
function isExportedByForceFilesystem(name) {
  return name === 'FS_createPath' ||
         name === 'FS_createDataFile' ||
         name === 'FS_createPreloadedFile' ||
         name === 'FS_unlink' ||
         name === 'addRunDependency' ||
         // The old FS has some functionality that WasmFS lacks.
         name === 'FS_createLazyFile' ||
         name === 'FS_createDevice' ||
         name === 'removeRunDependency';
}

/**
 * Intercept access to a global symbol.  This enables us to give informative
 * warnings/errors when folks attempt to use symbols they did not include in
 * their build, or no symbols that no longer exist.
 */
function hookGlobalSymbolAccess(sym, func) {
  // In MODULARIZE mode the generated code runs inside a function scope and not
  // the global scope, and JavaScript does not provide access to function scopes
  // so we cannot dynamically modify the scrope using `defineProperty` in this
  // case.
  //
  // In this mode we simply ignore requests for `hookGlobalSymbolAccess`. Since
  // this is a debug-only feature, skipping it is not major issue.
}

function missingGlobal(sym, msg) {
  hookGlobalSymbolAccess(sym, () => {
    warnOnce(`\`${sym}\` is not longer defined by emscripten. ${msg}`);
  });
}

missingGlobal('buffer', 'Please use HEAP8.buffer or wasmMemory.buffer');
missingGlobal('asm', 'Please use wasmExports instead');

function missingLibrarySymbol(sym) {
  hookGlobalSymbolAccess(sym, () => {
    // Can't `abort()` here because it would break code that does runtime
    // checks.  e.g. `if (typeof SDL === 'undefined')`.
    var msg = `\`${sym}\` is a library symbol and not included by default; add it to your library.js __deps or to DEFAULT_LIBRARY_FUNCS_TO_INCLUDE on the command line`;
    // DEFAULT_LIBRARY_FUNCS_TO_INCLUDE requires the name as it appears in
    // library.js, which means $name for a JS name with no prefix, or name
    // for a JS name like _name.
    var librarySymbol = sym;
    if (!librarySymbol.startsWith('_')) {
      librarySymbol = '$' + sym;
    }
    msg += ` (e.g. -sDEFAULT_LIBRARY_FUNCS_TO_INCLUDE='${librarySymbol}')`;
    if (isExportedByForceFilesystem(sym)) {
      msg += '. Alternatively, forcing filesystem support (-sFORCE_FILESYSTEM) can export this for you';
    }
    warnOnce(msg);
  });

  // Any symbol that is not included from the JS library is also (by definition)
  // not exported on the Module object.
  unexportedRuntimeSymbol(sym);
}

function unexportedRuntimeSymbol(sym) {
  if (!Object.getOwnPropertyDescriptor(Module, sym)) {
    Object.defineProperty(Module, sym, {
      configurable: true,
      get() {
        var msg = `'${sym}' was not exported. add it to EXPORTED_RUNTIME_METHODS (see the Emscripten FAQ)`;
        if (isExportedByForceFilesystem(sym)) {
          msg += '. Alternatively, forcing filesystem support (-sFORCE_FILESYSTEM) can export this for you';
        }
        abort(msg);
      }
    });
  }
}

// Used by XXXXX_DEBUG settings to output debug messages.
function dbg(...args) {
  // TODO(sbc): Make this configurable somehow.  Its not always convenient for
  // logging to show up as warnings.
  console.warn(...args);
}
// end include: runtime_debug.js
// === Body ===
// end include: preamble.js


  class ExitStatus {
      name = 'ExitStatus';
      constructor(status) {
        this.message = `Program terminated with exit(${status})`;
        this.status = status;
      }
    }

  var callRuntimeCallbacks = (callbacks) => {
      while (callbacks.length > 0) {
        // Pass the module as the first argument.
        callbacks.shift()(Module);
      }
    };

  
    /**
     * @param {number} ptr
     * @param {string} type
     */
  function getValue(ptr, type = 'i8') {
    if (type.endsWith('*')) type = '*';
    switch (type) {
      case 'i1': return HEAP8[ptr];
      case 'i8': return HEAP8[ptr];
      case 'i16': return HEAP16[((ptr)>>1)];
      case 'i32': return HEAP32[((ptr)>>2)];
      case 'i64': abort('to do getValue(i64) use WASM_BIGINT');
      case 'float': return HEAPF32[((ptr)>>2)];
      case 'double': return HEAPF64[((ptr)>>3)];
      case '*': return HEAPU32[((ptr)>>2)];
      default: abort(`invalid type for getValue: ${type}`);
    }
  }

  var noExitRuntime = Module['noExitRuntime'] || false;

  var ptrToString = (ptr) => {
      assert(typeof ptr === 'number');
      // With CAN_ADDRESS_2GB or MEMORY64, pointers are already unsigned.
      ptr >>>= 0;
      return '0x' + ptr.toString(16).padStart(8, '0');
    };

  
    /**
     * @param {number} ptr
     * @param {number} value
     * @param {string} type
     */
  function setValue(ptr, value, type = 'i8') {
    if (type.endsWith('*')) type = '*';
    switch (type) {
      case 'i1': HEAP8[ptr] = value; break;
      case 'i8': HEAP8[ptr] = value; break;
      case 'i16': HEAP16[((ptr)>>1)] = value; break;
      case 'i32': HEAP32[((ptr)>>2)] = value; break;
      case 'i64': abort('to do setValue(i64) use WASM_BIGINT');
      case 'float': HEAPF32[((ptr)>>2)] = value; break;
      case 'double': HEAPF64[((ptr)>>3)] = value; break;
      case '*': HEAPU32[((ptr)>>2)] = value; break;
      default: abort(`invalid type for setValue: ${type}`);
    }
  }

  var stackRestore = (val) => __emscripten_stack_restore(val);

  var stackSave = () => _emscripten_stack_get_current();

  var warnOnce = (text) => {
      warnOnce.shown ||= {};
      if (!warnOnce.shown[text]) {
        warnOnce.shown[text] = 1;
        if (ENVIRONMENT_IS_NODE) text = 'warning: ' + text;
        err(text);
      }
    };

  var jsStackTrace = () => new Error().stack.toString();
  
  /** @param {number=} flags */
  var getCallstack = (flags) => {
      var callstack = jsStackTrace();
  
      // Find the symbols in the callstack that corresponds to the functions that
      // report callstack information, and remove everything up to these from the
      // output.
      var iThisFunc = callstack.lastIndexOf('_emscripten_log');
      var iThisFunc2 = callstack.lastIndexOf('_emscripten_get_callstack');
      var iNextLine = callstack.indexOf('\n', Math.max(iThisFunc, iThisFunc2))+1;
      callstack = callstack.slice(iNextLine);
  
      // If user requested to see the original source stack, but no source map
      // information is available, just fall back to showing the JS stack.
      if (flags & 8 && typeof emscripten_source_map == 'undefined') {
        warnOnce('Source map information is not available, emscripten_log with EM_LOG_C_STACK will be ignored. Build with "--pre-js $EMSCRIPTEN/src/emscripten-source-map.min.js" linker flag to add source map loading to code.');
        flags ^= 8;
        flags |= 16;
      }
  
      // Process all lines:
      var lines = callstack.split('\n');
      callstack = '';
      // New FF30 with column info: extract components of form:
      // '       Object._main@http://server.com:4324:12'
      var newFirefoxRe = new RegExp('\\s*(.*?)@(.*?):([0-9]+):([0-9]+)');
      // Old FF without column info: extract components of form:
      // '       Object._main@http://server.com:4324'
      var firefoxRe = new RegExp('\\s*(.*?)@(.*):(.*)(:(.*))?');
      // Extract components of form:
      // '    at Object._main (http://server.com/file.html:4324:12)'
      var chromeRe = new RegExp('\\s*at (.*?) \\\((.*):(.*):(.*)\\\)');
  
      for (var l in lines) {
        var line = lines[l];
  
        var symbolName = '';
        var file = '';
        var lineno = 0;
        var column = 0;
  
        var parts = chromeRe.exec(line);
        if (parts && parts.length == 5) {
          symbolName = parts[1];
          file = parts[2];
          lineno = parts[3];
          column = parts[4];
        } else {
          parts = newFirefoxRe.exec(line) || firefoxRe.exec(line);
          if (parts && parts.length >= 4) {
            symbolName = parts[1];
            file = parts[2];
            lineno = parts[3];
            // Old Firefox doesn't carry column information, but in new FF30, it
            // is present. See https://bugzilla.mozilla.org/show_bug.cgi?id=762556
            column = parts[4]|0;
          } else {
            // Was not able to extract this line for demangling/sourcemapping
            // purposes. Output it as-is.
            callstack += line + '\n';
            continue;
          }
        }
  
        var haveSourceMap = false;
  
        if (flags & 8) {
          var orig = emscripten_source_map.originalPositionFor({line: lineno, column: column});
          haveSourceMap = orig?.source;
          if (haveSourceMap) {
            if (flags & 64) {
              orig.source = orig.source.substring(orig.source.replace(/\\/g, "/").lastIndexOf('/')+1);
            }
            callstack += `    at ${symbolName} (${orig.source}:${orig.line}:${orig.column})\n`;
          }
        }
        if ((flags & 16) || !haveSourceMap) {
          if (flags & 64) {
            file = file.substring(file.replace(/\\/g, "/").lastIndexOf('/')+1);
          }
          callstack += (haveSourceMap ? (`     = ${symbolName}`) : (`    at ${symbolName}`)) + ` (${file}:${lineno}:${column})\n`;
        }
      }
      // Trim extra whitespace at the end of the output.
      callstack = callstack.replace(/\s+$/, '');
      return callstack;
    };
  
  var wasmTableMirror = [];
  
  /** @type {WebAssembly.Table} */
  var wasmTable;
  var getWasmTableEntry = (funcPtr) => {
      var func = wasmTableMirror[funcPtr];
      if (!func) {
        if (funcPtr >= wasmTableMirror.length) wasmTableMirror.length = funcPtr + 1;
        /** @suppress {checkTypes} */
        wasmTableMirror[funcPtr] = func = wasmTable.get(funcPtr);
      }
      /** @suppress {checkTypes} */
      assert(wasmTable.get(funcPtr) == func, 'JavaScript-side Wasm function table mirror is out of date!');
      return func;
    };
  var __Unwind_Backtrace = (func, arg) => {
      var trace = getCallstack();
      var parts = trace.split('\n');
      for (var i = 0; i < parts.length; i++) {
        var ret = getWasmTableEntry(func)(0, arg);
        if (ret !== 0) return;
      }
    };

  var __Unwind_GetIPInfo = (context, ipBefore) => abort('Unwind_GetIPInfo');

  var ___call_sighandler = (fp, sig) => getWasmTableEntry(fp)(sig);

  var PATH = {
  isAbs:(path) => path.charAt(0) === '/',
  splitPath:(filename) => {
        var splitPathRe = /^(\/?|)([\s\S]*?)((?:\.{1,2}|[^\/]+?|)(\.[^.\/]*|))(?:[\/]*)$/;
        return splitPathRe.exec(filename).slice(1);
      },
  normalizeArray:(parts, allowAboveRoot) => {
        // if the path tries to go above the root, `up` ends up > 0
        var up = 0;
        for (var i = parts.length - 1; i >= 0; i--) {
          var last = parts[i];
          if (last === '.') {
            parts.splice(i, 1);
          } else if (last === '..') {
            parts.splice(i, 1);
            up++;
          } else if (up) {
            parts.splice(i, 1);
            up--;
          }
        }
        // if the path is allowed to go above the root, restore leading ..s
        if (allowAboveRoot) {
          for (; up; up--) {
            parts.unshift('..');
          }
        }
        return parts;
      },
  normalize:(path) => {
        var isAbsolute = PATH.isAbs(path),
            trailingSlash = path.substr(-1) === '/';
        // Normalize the path
        path = PATH.normalizeArray(path.split('/').filter((p) => !!p), !isAbsolute).join('/');
        if (!path && !isAbsolute) {
          path = '.';
        }
        if (path && trailingSlash) {
          path += '/';
        }
        return (isAbsolute ? '/' : '') + path;
      },
  dirname:(path) => {
        var result = PATH.splitPath(path),
            root = result[0],
            dir = result[1];
        if (!root && !dir) {
          // No dirname whatsoever
          return '.';
        }
        if (dir) {
          // It has a dirname, strip trailing slash
          dir = dir.substr(0, dir.length - 1);
        }
        return root + dir;
      },
  basename:(path) => {
        // EMSCRIPTEN return '/'' for '/', not an empty string
        if (path === '/') return '/';
        path = PATH.normalize(path);
        path = path.replace(/\/$/, "");
        var lastSlash = path.lastIndexOf('/');
        if (lastSlash === -1) return path;
        return path.substr(lastSlash+1);
      },
  join:(...paths) => PATH.normalize(paths.join('/')),
  join2:(l, r) => PATH.normalize(l + '/' + r),
  };
  
  var initRandomFill = () => {
      if (typeof crypto == 'object' && typeof crypto['getRandomValues'] == 'function') {
        // for modern web browsers
        return (view) => crypto.getRandomValues(view);
      } else
      if (ENVIRONMENT_IS_NODE) {
        // for nodejs with or without crypto support included
        try {
          var crypto_module = require('crypto');
          var randomFillSync = crypto_module['randomFillSync'];
          if (randomFillSync) {
            // nodejs with LTS crypto support
            return (view) => crypto_module['randomFillSync'](view);
          }
          // very old nodejs with the original crypto API
          var randomBytes = crypto_module['randomBytes'];
          return (view) => (
            view.set(randomBytes(view.byteLength)),
            // Return the original view to match modern native implementations.
            view
          );
        } catch (e) {
          // nodejs doesn't have crypto support
        }
      }
      // we couldn't find a proper implementation, as Math.random() is not suitable for /dev/random, see emscripten-core/emscripten/pull/7096
      abort('no cryptographic support found for randomDevice. consider polyfilling it if you want to use something insecure like Math.random(), e.g. put this in a --pre-js: var crypto = { getRandomValues: (array) => { for (var i = 0; i < array.length; i++) array[i] = (Math.random()*256)|0 } };');
    };
  var randomFill = (view) => {
      // Lazily init on the first invocation.
      return (randomFill = initRandomFill())(view);
    };
  
  
  
  var PATH_FS = {
  resolve:(...args) => {
        var resolvedPath = '',
          resolvedAbsolute = false;
        for (var i = args.length - 1; i >= -1 && !resolvedAbsolute; i--) {
          var path = (i >= 0) ? args[i] : FS.cwd();
          // Skip empty and invalid entries
          if (typeof path != 'string') {
            throw new TypeError('Arguments to path.resolve must be strings');
          } else if (!path) {
            return ''; // an invalid portion invalidates the whole thing
          }
          resolvedPath = path + '/' + resolvedPath;
          resolvedAbsolute = PATH.isAbs(path);
        }
        // At this point the path should be resolved to a full absolute path, but
        // handle relative paths to be safe (might happen when process.cwd() fails)
        resolvedPath = PATH.normalizeArray(resolvedPath.split('/').filter((p) => !!p), !resolvedAbsolute).join('/');
        return ((resolvedAbsolute ? '/' : '') + resolvedPath) || '.';
      },
  relative:(from, to) => {
        from = PATH_FS.resolve(from).substr(1);
        to = PATH_FS.resolve(to).substr(1);
        function trim(arr) {
          var start = 0;
          for (; start < arr.length; start++) {
            if (arr[start] !== '') break;
          }
          var end = arr.length - 1;
          for (; end >= 0; end--) {
            if (arr[end] !== '') break;
          }
          if (start > end) return [];
          return arr.slice(start, end - start + 1);
        }
        var fromParts = trim(from.split('/'));
        var toParts = trim(to.split('/'));
        var length = Math.min(fromParts.length, toParts.length);
        var samePartsLength = length;
        for (var i = 0; i < length; i++) {
          if (fromParts[i] !== toParts[i]) {
            samePartsLength = i;
            break;
          }
        }
        var outputParts = [];
        for (var i = samePartsLength; i < fromParts.length; i++) {
          outputParts.push('..');
        }
        outputParts = outputParts.concat(toParts.slice(samePartsLength));
        return outputParts.join('/');
      },
  };
  
  
  var UTF8Decoder = typeof TextDecoder != 'undefined' ? new TextDecoder() : undefined;
  
    /**
     * Given a pointer 'idx' to a null-terminated UTF8-encoded string in the given
     * array that contains uint8 values, returns a copy of that string as a
     * Javascript String object.
     * heapOrArray is either a regular array, or a JavaScript typed array view.
     * @param {number=} idx
     * @param {number=} maxBytesToRead
     * @return {string}
     */
  var UTF8ArrayToString = (heapOrArray, idx = 0, maxBytesToRead = NaN) => {
      var endIdx = idx + maxBytesToRead;
      var endPtr = idx;
      // TextDecoder needs to know the byte length in advance, it doesn't stop on
      // null terminator by itself.  Also, use the length info to avoid running tiny
      // strings through TextDecoder, since .subarray() allocates garbage.
      // (As a tiny code save trick, compare endPtr against endIdx using a negation,
      // so that undefined/NaN means Infinity)
      while (heapOrArray[endPtr] && !(endPtr >= endIdx)) ++endPtr;
  
      if (endPtr - idx > 16 && heapOrArray.buffer && UTF8Decoder) {
        return UTF8Decoder.decode(heapOrArray.subarray(idx, endPtr));
      }
      var str = '';
      // If building with TextDecoder, we have already computed the string length
      // above, so test loop end condition against that
      while (idx < endPtr) {
        // For UTF8 byte structure, see:
        // http://en.wikipedia.org/wiki/UTF-8#Description
        // https://www.ietf.org/rfc/rfc2279.txt
        // https://tools.ietf.org/html/rfc3629
        var u0 = heapOrArray[idx++];
        if (!(u0 & 0x80)) { str += String.fromCharCode(u0); continue; }
        var u1 = heapOrArray[idx++] & 63;
        if ((u0 & 0xE0) == 0xC0) { str += String.fromCharCode(((u0 & 31) << 6) | u1); continue; }
        var u2 = heapOrArray[idx++] & 63;
        if ((u0 & 0xF0) == 0xE0) {
          u0 = ((u0 & 15) << 12) | (u1 << 6) | u2;
        } else {
          if ((u0 & 0xF8) != 0xF0) warnOnce('Invalid UTF-8 leading byte ' + ptrToString(u0) + ' encountered when deserializing a UTF-8 string in wasm memory to a JS string!');
          u0 = ((u0 & 7) << 18) | (u1 << 12) | (u2 << 6) | (heapOrArray[idx++] & 63);
        }
  
        if (u0 < 0x10000) {
          str += String.fromCharCode(u0);
        } else {
          var ch = u0 - 0x10000;
          str += String.fromCharCode(0xD800 | (ch >> 10), 0xDC00 | (ch & 0x3FF));
        }
      }
      return str;
    };
  
  var FS_stdin_getChar_buffer = [];
  
  var lengthBytesUTF8 = (str) => {
      var len = 0;
      for (var i = 0; i < str.length; ++i) {
        // Gotcha: charCodeAt returns a 16-bit word that is a UTF-16 encoded code
        // unit, not a Unicode code point of the character! So decode
        // UTF16->UTF32->UTF8.
        // See http://unicode.org/faq/utf_bom.html#utf16-3
        var c = str.charCodeAt(i); // possibly a lead surrogate
        if (c <= 0x7F) {
          len++;
        } else if (c <= 0x7FF) {
          len += 2;
        } else if (c >= 0xD800 && c <= 0xDFFF) {
          len += 4; ++i;
        } else {
          len += 3;
        }
      }
      return len;
    };
  
  var stringToUTF8Array = (str, heap, outIdx, maxBytesToWrite) => {
      assert(typeof str === 'string', `stringToUTF8Array expects a string (got ${typeof str})`);
      // Parameter maxBytesToWrite is not optional. Negative values, 0, null,
      // undefined and false each don't write out any bytes.
      if (!(maxBytesToWrite > 0))
        return 0;
  
      var startIdx = outIdx;
      var endIdx = outIdx + maxBytesToWrite - 1; // -1 for string null terminator.
      for (var i = 0; i < str.length; ++i) {
        // Gotcha: charCodeAt returns a 16-bit word that is a UTF-16 encoded code
        // unit, not a Unicode code point of the character! So decode
        // UTF16->UTF32->UTF8.
        // See http://unicode.org/faq/utf_bom.html#utf16-3
        // For UTF8 byte structure, see http://en.wikipedia.org/wiki/UTF-8#Description
        // and https://www.ietf.org/rfc/rfc2279.txt
        // and https://tools.ietf.org/html/rfc3629
        var u = str.charCodeAt(i); // possibly a lead surrogate
        if (u >= 0xD800 && u <= 0xDFFF) {
          var u1 = str.charCodeAt(++i);
          u = 0x10000 + ((u & 0x3FF) << 10) | (u1 & 0x3FF);
        }
        if (u <= 0x7F) {
          if (outIdx >= endIdx) break;
          heap[outIdx++] = u;
        } else if (u <= 0x7FF) {
          if (outIdx + 1 >= endIdx) break;
          heap[outIdx++] = 0xC0 | (u >> 6);
          heap[outIdx++] = 0x80 | (u & 63);
        } else if (u <= 0xFFFF) {
          if (outIdx + 2 >= endIdx) break;
          heap[outIdx++] = 0xE0 | (u >> 12);
          heap[outIdx++] = 0x80 | ((u >> 6) & 63);
          heap[outIdx++] = 0x80 | (u & 63);
        } else {
          if (outIdx + 3 >= endIdx) break;
          if (u > 0x10FFFF) warnOnce('Invalid Unicode code point ' + ptrToString(u) + ' encountered when serializing a JS string to a UTF-8 string in wasm memory! (Valid unicode code points should be in range 0-0x10FFFF).');
          heap[outIdx++] = 0xF0 | (u >> 18);
          heap[outIdx++] = 0x80 | ((u >> 12) & 63);
          heap[outIdx++] = 0x80 | ((u >> 6) & 63);
          heap[outIdx++] = 0x80 | (u & 63);
        }
      }
      // Null-terminate the pointer to the buffer.
      heap[outIdx] = 0;
      return outIdx - startIdx;
    };
  /** @type {function(string, boolean=, number=)} */
  function intArrayFromString(stringy, dontAddNull, length) {
    var len = length > 0 ? length : lengthBytesUTF8(stringy)+1;
    var u8array = new Array(len);
    var numBytesWritten = stringToUTF8Array(stringy, u8array, 0, u8array.length);
    if (dontAddNull) u8array.length = numBytesWritten;
    return u8array;
  }
  var FS_stdin_getChar = () => {
      if (!FS_stdin_getChar_buffer.length) {
        var result = null;
        if (ENVIRONMENT_IS_NODE) {
          // we will read data by chunks of BUFSIZE
          var BUFSIZE = 256;
          var buf = Buffer.alloc(BUFSIZE);
          var bytesRead = 0;
  
          // For some reason we must suppress a closure warning here, even though
          // fd definitely exists on process.stdin, and is even the proper way to
          // get the fd of stdin,
          // https://github.com/nodejs/help/issues/2136#issuecomment-523649904
          // This started to happen after moving this logic out of library_tty.js,
          // so it is related to the surrounding code in some unclear manner.
          /** @suppress {missingProperties} */
          var fd = process.stdin.fd;
  
          try {
            bytesRead = fs.readSync(fd, buf, 0, BUFSIZE);
          } catch(e) {
            // Cross-platform differences: on Windows, reading EOF throws an
            // exception, but on other OSes, reading EOF returns 0. Uniformize
            // behavior by treating the EOF exception to return 0.
            if (e.toString().includes('EOF')) bytesRead = 0;
            else throw e;
          }
  
          if (bytesRead > 0) {
            result = buf.slice(0, bytesRead).toString('utf-8');
          }
        } else
        if (typeof window != 'undefined' &&
          typeof window.prompt == 'function') {
          // Browser.
          result = window.prompt('Input: ');  // returns null on cancel
          if (result !== null) {
            result += '\n';
          }
        } else
        {}
        if (!result) {
          return null;
        }
        FS_stdin_getChar_buffer = intArrayFromString(result, true);
      }
      return FS_stdin_getChar_buffer.shift();
    };
  var TTY = {
  ttys:[],
  init() {
        // https://github.com/emscripten-core/emscripten/pull/1555
        // if (ENVIRONMENT_IS_NODE) {
        //   // currently, FS.init does not distinguish if process.stdin is a file or TTY
        //   // device, it always assumes it's a TTY device. because of this, we're forcing
        //   // process.stdin to UTF8 encoding to at least make stdin reading compatible
        //   // with text files until FS.init can be refactored.
        //   process.stdin.setEncoding('utf8');
        // }
      },
  shutdown() {
        // https://github.com/emscripten-core/emscripten/pull/1555
        // if (ENVIRONMENT_IS_NODE) {
        //   // inolen: any idea as to why node -e 'process.stdin.read()' wouldn't exit immediately (with process.stdin being a tty)?
        //   // isaacs: because now it's reading from the stream, you've expressed interest in it, so that read() kicks off a _read() which creates a ReadReq operation
        //   // inolen: I thought read() in that case was a synchronous operation that just grabbed some amount of buffered data if it exists?
        //   // isaacs: it is. but it also triggers a _read() call, which calls readStart() on the handle
        //   // isaacs: do process.stdin.pause() and i'd think it'd probably close the pending call
        //   process.stdin.pause();
        // }
      },
  register(dev, ops) {
        TTY.ttys[dev] = { input: [], output: [], ops: ops };
        FS.registerDevice(dev, TTY.stream_ops);
      },
  stream_ops:{
  open(stream) {
          var tty = TTY.ttys[stream.node.rdev];
          if (!tty) {
            throw new FS.ErrnoError(43);
          }
          stream.tty = tty;
          stream.seekable = false;
        },
  close(stream) {
          // flush any pending line data
          stream.tty.ops.fsync(stream.tty);
        },
  fsync(stream) {
          stream.tty.ops.fsync(stream.tty);
        },
  read(stream, buffer, offset, length, pos /* ignored */) {
          if (!stream.tty || !stream.tty.ops.get_char) {
            throw new FS.ErrnoError(60);
          }
          var bytesRead = 0;
          for (var i = 0; i < length; i++) {
            var result;
            try {
              result = stream.tty.ops.get_char(stream.tty);
            } catch (e) {
              throw new FS.ErrnoError(29);
            }
            if (result === undefined && bytesRead === 0) {
              throw new FS.ErrnoError(6);
            }
            if (result === null || result === undefined) break;
            bytesRead++;
            buffer[offset+i] = result;
          }
          if (bytesRead) {
            stream.node.atime = Date.now();
          }
          return bytesRead;
        },
  write(stream, buffer, offset, length, pos) {
          if (!stream.tty || !stream.tty.ops.put_char) {
            throw new FS.ErrnoError(60);
          }
          try {
            for (var i = 0; i < length; i++) {
              stream.tty.ops.put_char(stream.tty, buffer[offset+i]);
            }
          } catch (e) {
            throw new FS.ErrnoError(29);
          }
          if (length) {
            stream.node.mtime = stream.node.ctime = Date.now();
          }
          return i;
        },
  },
  default_tty_ops:{
  get_char(tty) {
          return FS_stdin_getChar();
        },
  put_char(tty, val) {
          if (val === null || val === 10) {
            out(UTF8ArrayToString(tty.output));
            tty.output = [];
          } else {
            if (val != 0) tty.output.push(val); // val == 0 would cut text output off in the middle.
          }
        },
  fsync(tty) {
          if (tty.output && tty.output.length > 0) {
            out(UTF8ArrayToString(tty.output));
            tty.output = [];
          }
        },
  ioctl_tcgets(tty) {
          // typical setting
          return {
            c_iflag: 25856,
            c_oflag: 5,
            c_cflag: 191,
            c_lflag: 35387,
            c_cc: [
              0x03, 0x1c, 0x7f, 0x15, 0x04, 0x00, 0x01, 0x00, 0x11, 0x13, 0x1a, 0x00,
              0x12, 0x0f, 0x17, 0x16, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
              0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
            ]
          };
        },
  ioctl_tcsets(tty, optional_actions, data) {
          // currently just ignore
          return 0;
        },
  ioctl_tiocgwinsz(tty) {
          return [24, 80];
        },
  },
  default_tty1_ops:{
  put_char(tty, val) {
          if (val === null || val === 10) {
            err(UTF8ArrayToString(tty.output));
            tty.output = [];
          } else {
            if (val != 0) tty.output.push(val);
          }
        },
  fsync(tty) {
          if (tty.output && tty.output.length > 0) {
            err(UTF8ArrayToString(tty.output));
            tty.output = [];
          }
        },
  },
  };
  
  
  var zeroMemory = (address, size) => {
      HEAPU8.fill(0, address, address + size);
    };
  
  var alignMemory = (size, alignment) => {
      assert(alignment, "alignment argument is required");
      return Math.ceil(size / alignment) * alignment;
    };
  var mmapAlloc = (size) => {
      size = alignMemory(size, 65536);
      var ptr = _emscripten_builtin_memalign(65536, size);
      if (ptr) zeroMemory(ptr, size);
      return ptr;
    };
  var MEMFS = {
  ops_table:null,
  mount(mount) {
        return MEMFS.createNode(null, '/', 16895, 0);
      },
  createNode(parent, name, mode, dev) {
        if (FS.isBlkdev(mode) || FS.isFIFO(mode)) {
          // no supported
          throw new FS.ErrnoError(63);
        }
        MEMFS.ops_table ||= {
          dir: {
            node: {
              getattr: MEMFS.node_ops.getattr,
              setattr: MEMFS.node_ops.setattr,
              lookup: MEMFS.node_ops.lookup,
              mknod: MEMFS.node_ops.mknod,
              rename: MEMFS.node_ops.rename,
              unlink: MEMFS.node_ops.unlink,
              rmdir: MEMFS.node_ops.rmdir,
              readdir: MEMFS.node_ops.readdir,
              symlink: MEMFS.node_ops.symlink
            },
            stream: {
              llseek: MEMFS.stream_ops.llseek
            }
          },
          file: {
            node: {
              getattr: MEMFS.node_ops.getattr,
              setattr: MEMFS.node_ops.setattr
            },
            stream: {
              llseek: MEMFS.stream_ops.llseek,
              read: MEMFS.stream_ops.read,
              write: MEMFS.stream_ops.write,
              allocate: MEMFS.stream_ops.allocate,
              mmap: MEMFS.stream_ops.mmap,
              msync: MEMFS.stream_ops.msync
            }
          },
          link: {
            node: {
              getattr: MEMFS.node_ops.getattr,
              setattr: MEMFS.node_ops.setattr,
              readlink: MEMFS.node_ops.readlink
            },
            stream: {}
          },
          chrdev: {
            node: {
              getattr: MEMFS.node_ops.getattr,
              setattr: MEMFS.node_ops.setattr
            },
            stream: FS.chrdev_stream_ops
          }
        };
        var node = FS.createNode(parent, name, mode, dev);
        if (FS.isDir(node.mode)) {
          node.node_ops = MEMFS.ops_table.dir.node;
          node.stream_ops = MEMFS.ops_table.dir.stream;
          node.contents = {};
        } else if (FS.isFile(node.mode)) {
          node.node_ops = MEMFS.ops_table.file.node;
          node.stream_ops = MEMFS.ops_table.file.stream;
          node.usedBytes = 0; // The actual number of bytes used in the typed array, as opposed to contents.length which gives the whole capacity.
          // When the byte data of the file is populated, this will point to either a typed array, or a normal JS array. Typed arrays are preferred
          // for performance, and used by default. However, typed arrays are not resizable like normal JS arrays are, so there is a small disk size
          // penalty involved for appending file writes that continuously grow a file similar to std::vector capacity vs used -scheme.
          node.contents = null; 
        } else if (FS.isLink(node.mode)) {
          node.node_ops = MEMFS.ops_table.link.node;
          node.stream_ops = MEMFS.ops_table.link.stream;
        } else if (FS.isChrdev(node.mode)) {
          node.node_ops = MEMFS.ops_table.chrdev.node;
          node.stream_ops = MEMFS.ops_table.chrdev.stream;
        }
        node.atime = node.mtime = node.ctime = Date.now();
        // add the new node to the parent
        if (parent) {
          parent.contents[name] = node;
          parent.atime = parent.mtime = parent.ctime = node.atime;
        }
        return node;
      },
  getFileDataAsTypedArray(node) {
        if (!node.contents) return new Uint8Array(0);
        if (node.contents.subarray) return node.contents.subarray(0, node.usedBytes); // Make sure to not return excess unused bytes.
        return new Uint8Array(node.contents);
      },
  expandFileStorage(node, newCapacity) {
        var prevCapacity = node.contents ? node.contents.length : 0;
        if (prevCapacity >= newCapacity) return; // No need to expand, the storage was already large enough.
        // Don't expand strictly to the given requested limit if it's only a very small increase, but instead geometrically grow capacity.
        // For small filesizes (<1MB), perform size*2 geometric increase, but for large sizes, do a much more conservative size*1.125 increase to
        // avoid overshooting the allocation cap by a very large margin.
        var CAPACITY_DOUBLING_MAX = 1024 * 1024;
        newCapacity = Math.max(newCapacity, (prevCapacity * (prevCapacity < CAPACITY_DOUBLING_MAX ? 2.0 : 1.125)) >>> 0);
        if (prevCapacity != 0) newCapacity = Math.max(newCapacity, 256); // At minimum allocate 256b for each file when expanding.
        var oldContents = node.contents;
        node.contents = new Uint8Array(newCapacity); // Allocate new storage.
        if (node.usedBytes > 0) node.contents.set(oldContents.subarray(0, node.usedBytes), 0); // Copy old data over to the new storage.
      },
  resizeFileStorage(node, newSize) {
        if (node.usedBytes == newSize) return;
        if (newSize == 0) {
          node.contents = null; // Fully decommit when requesting a resize to zero.
          node.usedBytes = 0;
        } else {
          var oldContents = node.contents;
          node.contents = new Uint8Array(newSize); // Allocate new storage.
          if (oldContents) {
            node.contents.set(oldContents.subarray(0, Math.min(newSize, node.usedBytes))); // Copy old data over to the new storage.
          }
          node.usedBytes = newSize;
        }
      },
  node_ops:{
  getattr(node) {
          var attr = {};
          // device numbers reuse inode numbers.
          attr.dev = FS.isChrdev(node.mode) ? node.id : 1;
          attr.ino = node.id;
          attr.mode = node.mode;
          attr.nlink = 1;
          attr.uid = 0;
          attr.gid = 0;
          attr.rdev = node.rdev;
          if (FS.isDir(node.mode)) {
            attr.size = 4096;
          } else if (FS.isFile(node.mode)) {
            attr.size = node.usedBytes;
          } else if (FS.isLink(node.mode)) {
            attr.size = node.link.length;
          } else {
            attr.size = 0;
          }
          attr.atime = new Date(node.atime);
          attr.mtime = new Date(node.mtime);
          attr.ctime = new Date(node.ctime);
          // NOTE: In our implementation, st_blocks = Math.ceil(st_size/st_blksize),
          //       but this is not required by the standard.
          attr.blksize = 4096;
          attr.blocks = Math.ceil(attr.size / attr.blksize);
          return attr;
        },
  setattr(node, attr) {
          for (const key of ["mode", "atime", "mtime", "ctime"]) {
            if (attr[key]) {
              node[key] = attr[key];
            }
          }
          if (attr.size !== undefined) {
            MEMFS.resizeFileStorage(node, attr.size);
          }
        },
  lookup(parent, name) {
          throw new FS.ErrnoError(44);
        },
  mknod(parent, name, mode, dev) {
          return MEMFS.createNode(parent, name, mode, dev);
        },
  rename(old_node, new_dir, new_name) {
          var new_node;
          try {
            new_node = FS.lookupNode(new_dir, new_name);
          } catch (e) {}
          if (new_node) {
            if (FS.isDir(old_node.mode)) {
              // if we're overwriting a directory at new_name, make sure it's empty.
              for (var i in new_node.contents) {
                throw new FS.ErrnoError(55);
              }
            }
            FS.hashRemoveNode(new_node);
          }
          // do the internal rewiring
          delete old_node.parent.contents[old_node.name];
          new_dir.contents[new_name] = old_node;
          old_node.name = new_name;
          new_dir.ctime = new_dir.mtime = old_node.parent.ctime = old_node.parent.mtime = Date.now();
        },
  unlink(parent, name) {
          delete parent.contents[name];
          parent.ctime = parent.mtime = Date.now();
        },
  rmdir(parent, name) {
          var node = FS.lookupNode(parent, name);
          for (var i in node.contents) {
            throw new FS.ErrnoError(55);
          }
          delete parent.contents[name];
          parent.ctime = parent.mtime = Date.now();
        },
  readdir(node) {
          return ['.', '..', ...Object.keys(node.contents)];
        },
  symlink(parent, newname, oldpath) {
          var node = MEMFS.createNode(parent, newname, 0o777 | 40960, 0);
          node.link = oldpath;
          return node;
        },
  readlink(node) {
          if (!FS.isLink(node.mode)) {
            throw new FS.ErrnoError(28);
          }
          return node.link;
        },
  },
  stream_ops:{
  read(stream, buffer, offset, length, position) {
          var contents = stream.node.contents;
          if (position >= stream.node.usedBytes) return 0;
          var size = Math.min(stream.node.usedBytes - position, length);
          assert(size >= 0);
          if (size > 8 && contents.subarray) { // non-trivial, and typed array
            buffer.set(contents.subarray(position, position + size), offset);
          } else {
            for (var i = 0; i < size; i++) buffer[offset + i] = contents[position + i];
          }
          return size;
        },
  write(stream, buffer, offset, length, position, canOwn) {
          // The data buffer should be a typed array view
          assert(!(buffer instanceof ArrayBuffer));
          // If the buffer is located in main memory (HEAP), and if
          // memory can grow, we can't hold on to references of the
          // memory buffer, as they may get invalidated. That means we
          // need to do copy its contents.
          if (buffer.buffer === HEAP8.buffer) {
            canOwn = false;
          }
  
          if (!length) return 0;
          var node = stream.node;
          node.mtime = node.ctime = Date.now();
  
          if (buffer.subarray && (!node.contents || node.contents.subarray)) { // This write is from a typed array to a typed array?
            if (canOwn) {
              assert(position === 0, 'canOwn must imply no weird position inside the file');
              node.contents = buffer.subarray(offset, offset + length);
              node.usedBytes = length;
              return length;
            } else if (node.usedBytes === 0 && position === 0) { // If this is a simple first write to an empty file, do a fast set since we don't need to care about old data.
              node.contents = buffer.slice(offset, offset + length);
              node.usedBytes = length;
              return length;
            } else if (position + length <= node.usedBytes) { // Writing to an already allocated and used subrange of the file?
              node.contents.set(buffer.subarray(offset, offset + length), position);
              return length;
            }
          }
  
          // Appending to an existing file and we need to reallocate, or source data did not come as a typed array.
          MEMFS.expandFileStorage(node, position+length);
          if (node.contents.subarray && buffer.subarray) {
            // Use typed array write which is available.
            node.contents.set(buffer.subarray(offset, offset + length), position);
          } else {
            for (var i = 0; i < length; i++) {
             node.contents[position + i] = buffer[offset + i]; // Or fall back to manual write if not.
            }
          }
          node.usedBytes = Math.max(node.usedBytes, position + length);
          return length;
        },
  llseek(stream, offset, whence) {
          var position = offset;
          if (whence === 1) {
            position += stream.position;
          } else if (whence === 2) {
            if (FS.isFile(stream.node.mode)) {
              position += stream.node.usedBytes;
            }
          }
          if (position < 0) {
            throw new FS.ErrnoError(28);
          }
          return position;
        },
  allocate(stream, offset, length) {
          MEMFS.expandFileStorage(stream.node, offset + length);
          stream.node.usedBytes = Math.max(stream.node.usedBytes, offset + length);
        },
  mmap(stream, length, position, prot, flags) {
          if (!FS.isFile(stream.node.mode)) {
            throw new FS.ErrnoError(43);
          }
          var ptr;
          var allocated;
          var contents = stream.node.contents;
          // Only make a new copy when MAP_PRIVATE is specified.
          if (!(flags & 2) && contents && contents.buffer === HEAP8.buffer) {
            // We can't emulate MAP_SHARED when the file is not backed by the
            // buffer we're mapping to (e.g. the HEAP buffer).
            allocated = false;
            ptr = contents.byteOffset;
          } else {
            allocated = true;
            ptr = mmapAlloc(length);
            if (!ptr) {
              throw new FS.ErrnoError(48);
            }
            if (contents) {
              // Try to avoid unnecessary slices.
              if (position > 0 || position + length < contents.length) {
                if (contents.subarray) {
                  contents = contents.subarray(position, position + length);
                } else {
                  contents = Array.prototype.slice.call(contents, position, position + length);
                }
              }
              HEAP8.set(contents, ptr);
            }
          }
          return { ptr, allocated };
        },
  msync(stream, buffer, offset, length, mmapFlags) {
          MEMFS.stream_ops.write(stream, buffer, 0, length, offset, false);
          // should we check if bytesWritten and length are the same?
          return 0;
        },
  },
  };
  
  var asyncLoad = async (url) => {
      var arrayBuffer = await readAsync(url);
      assert(arrayBuffer, `Loading data file "${url}" failed (no arrayBuffer).`);
      return new Uint8Array(arrayBuffer);
    };
  
  
  var FS_createDataFile = (parent, name, fileData, canRead, canWrite, canOwn) => {
      FS.createDataFile(parent, name, fileData, canRead, canWrite, canOwn);
    };
  
  var preloadPlugins = Module['preloadPlugins'] || [];
  var FS_handledByPreloadPlugin = (byteArray, fullname, finish, onerror) => {
      // Ensure plugins are ready.
      if (typeof Browser != 'undefined') Browser.init();
  
      var handled = false;
      preloadPlugins.forEach((plugin) => {
        if (handled) return;
        if (plugin['canHandle'](fullname)) {
          plugin['handle'](byteArray, fullname, finish, onerror);
          handled = true;
        }
      });
      return handled;
    };
  var FS_createPreloadedFile = (parent, name, url, canRead, canWrite, onload, onerror, dontCreateFile, canOwn, preFinish) => {
      // TODO we should allow people to just pass in a complete filename instead
      // of parent and name being that we just join them anyways
      var fullname = name ? PATH_FS.resolve(PATH.join2(parent, name)) : parent;
      var dep = getUniqueRunDependency(`cp ${fullname}`); // might have several active requests for the same fullname
      function processData(byteArray) {
        function finish(byteArray) {
          preFinish?.();
          if (!dontCreateFile) {
            FS_createDataFile(parent, name, byteArray, canRead, canWrite, canOwn);
          }
          onload?.();
          removeRunDependency(dep);
        }
        if (FS_handledByPreloadPlugin(byteArray, fullname, finish, () => {
          onerror?.();
          removeRunDependency(dep);
        })) {
          return;
        }
        finish(byteArray);
      }
      addRunDependency(dep);
      if (typeof url == 'string') {
        asyncLoad(url).then(processData, onerror);
      } else {
        processData(url);
      }
    };
  
  var FS_modeStringToFlags = (str) => {
      var flagModes = {
        'r': 0,
        'r+': 2,
        'w': 512 | 64 | 1,
        'w+': 512 | 64 | 2,
        'a': 1024 | 64 | 1,
        'a+': 1024 | 64 | 2,
      };
      var flags = flagModes[str];
      if (typeof flags == 'undefined') {
        throw new Error(`Unknown file open mode: ${str}`);
      }
      return flags;
    };
  
  var FS_getMode = (canRead, canWrite) => {
      var mode = 0;
      if (canRead) mode |= 292 | 73;
      if (canWrite) mode |= 146;
      return mode;
    };
  
  
  
  
  
  
    /**
     * Given a pointer 'ptr' to a null-terminated UTF8-encoded string in the
     * emscripten HEAP, returns a copy of that string as a Javascript String object.
     *
     * @param {number} ptr
     * @param {number=} maxBytesToRead - An optional length that specifies the
     *   maximum number of bytes to read. You can omit this parameter to scan the
     *   string until the first 0 byte. If maxBytesToRead is passed, and the string
     *   at [ptr, ptr+maxBytesToReadr[ contains a null byte in the middle, then the
     *   string will cut short at that byte index (i.e. maxBytesToRead will not
     *   produce a string of exact length [ptr, ptr+maxBytesToRead[) N.B. mixing
     *   frequent uses of UTF8ToString() with and without maxBytesToRead may throw
     *   JS JIT optimizations off, so it is worth to consider consistently using one
     * @return {string}
     */
  var UTF8ToString = (ptr, maxBytesToRead) => {
      assert(typeof ptr == 'number', `UTF8ToString expects a number (got ${typeof ptr})`);
      return ptr ? UTF8ArrayToString(HEAPU8, ptr, maxBytesToRead) : '';
    };
  
  var strError = (errno) => UTF8ToString(_strerror(errno));
  
  var ERRNO_CODES = {
      'EPERM': 63,
      'ENOENT': 44,
      'ESRCH': 71,
      'EINTR': 27,
      'EIO': 29,
      'ENXIO': 60,
      'E2BIG': 1,
      'ENOEXEC': 45,
      'EBADF': 8,
      'ECHILD': 12,
      'EAGAIN': 6,
      'EWOULDBLOCK': 6,
      'ENOMEM': 48,
      'EACCES': 2,
      'EFAULT': 21,
      'ENOTBLK': 105,
      'EBUSY': 10,
      'EEXIST': 20,
      'EXDEV': 75,
      'ENODEV': 43,
      'ENOTDIR': 54,
      'EISDIR': 31,
      'EINVAL': 28,
      'ENFILE': 41,
      'EMFILE': 33,
      'ENOTTY': 59,
      'ETXTBSY': 74,
      'EFBIG': 22,
      'ENOSPC': 51,
      'ESPIPE': 70,
      'EROFS': 69,
      'EMLINK': 34,
      'EPIPE': 64,
      'EDOM': 18,
      'ERANGE': 68,
      'ENOMSG': 49,
      'EIDRM': 24,
      'ECHRNG': 106,
      'EL2NSYNC': 156,
      'EL3HLT': 107,
      'EL3RST': 108,
      'ELNRNG': 109,
      'EUNATCH': 110,
      'ENOCSI': 111,
      'EL2HLT': 112,
      'EDEADLK': 16,
      'ENOLCK': 46,
      'EBADE': 113,
      'EBADR': 114,
      'EXFULL': 115,
      'ENOANO': 104,
      'EBADRQC': 103,
      'EBADSLT': 102,
      'EDEADLOCK': 16,
      'EBFONT': 101,
      'ENOSTR': 100,
      'ENODATA': 116,
      'ETIME': 117,
      'ENOSR': 118,
      'ENONET': 119,
      'ENOPKG': 120,
      'EREMOTE': 121,
      'ENOLINK': 47,
      'EADV': 122,
      'ESRMNT': 123,
      'ECOMM': 124,
      'EPROTO': 65,
      'EMULTIHOP': 36,
      'EDOTDOT': 125,
      'EBADMSG': 9,
      'ENOTUNIQ': 126,
      'EBADFD': 127,
      'EREMCHG': 128,
      'ELIBACC': 129,
      'ELIBBAD': 130,
      'ELIBSCN': 131,
      'ELIBMAX': 132,
      'ELIBEXEC': 133,
      'ENOSYS': 52,
      'ENOTEMPTY': 55,
      'ENAMETOOLONG': 37,
      'ELOOP': 32,
      'EOPNOTSUPP': 138,
      'EPFNOSUPPORT': 139,
      'ECONNRESET': 15,
      'ENOBUFS': 42,
      'EAFNOSUPPORT': 5,
      'EPROTOTYPE': 67,
      'ENOTSOCK': 57,
      'ENOPROTOOPT': 50,
      'ESHUTDOWN': 140,
      'ECONNREFUSED': 14,
      'EADDRINUSE': 3,
      'ECONNABORTED': 13,
      'ENETUNREACH': 40,
      'ENETDOWN': 38,
      'ETIMEDOUT': 73,
      'EHOSTDOWN': 142,
      'EHOSTUNREACH': 23,
      'EINPROGRESS': 26,
      'EALREADY': 7,
      'EDESTADDRREQ': 17,
      'EMSGSIZE': 35,
      'EPROTONOSUPPORT': 66,
      'ESOCKTNOSUPPORT': 137,
      'EADDRNOTAVAIL': 4,
      'ENETRESET': 39,
      'EISCONN': 30,
      'ENOTCONN': 53,
      'ETOOMANYREFS': 141,
      'EUSERS': 136,
      'EDQUOT': 19,
      'ESTALE': 72,
      'ENOTSUP': 138,
      'ENOMEDIUM': 148,
      'EILSEQ': 25,
      'EOVERFLOW': 61,
      'ECANCELED': 11,
      'ENOTRECOVERABLE': 56,
      'EOWNERDEAD': 62,
      'ESTRPIPE': 135,
    };
  var FS = {
  root:null,
  mounts:[],
  devices:{
  },
  streams:[],
  nextInode:1,
  nameTable:null,
  currentPath:"/",
  initialized:false,
  ignorePermissions:true,
  ErrnoError:class extends Error {
        name = 'ErrnoError';
        // We set the `name` property to be able to identify `FS.ErrnoError`
        // - the `name` is a standard ECMA-262 property of error objects. Kind of good to have it anyway.
        // - when using PROXYFS, an error can come from an underlying FS
        // as different FS objects have their own FS.ErrnoError each,
        // the test `err instanceof FS.ErrnoError` won't detect an error coming from another filesystem, causing bugs.
        // we'll use the reliable test `err.name == "ErrnoError"` instead
        constructor(errno) {
          super(runtimeInitialized ? strError(errno) : '');
          this.errno = errno;
          for (var key in ERRNO_CODES) {
            if (ERRNO_CODES[key] === errno) {
              this.code = key;
              break;
            }
          }
        }
      },
  filesystems:null,
  syncFSRequests:0,
  readFiles:{
  },
  FSStream:class {
        shared = {};
        get object() {
          return this.node;
        }
        set object(val) {
          this.node = val;
        }
        get isRead() {
          return (this.flags & 2097155) !== 1;
        }
        get isWrite() {
          return (this.flags & 2097155) !== 0;
        }
        get isAppend() {
          return (this.flags & 1024);
        }
        get flags() {
          return this.shared.flags;
        }
        set flags(val) {
          this.shared.flags = val;
        }
        get position() {
          return this.shared.position;
        }
        set position(val) {
          this.shared.position = val;
        }
      },
  FSNode:class {
        node_ops = {};
        stream_ops = {};
        readMode = 292 | 73;
        writeMode = 146;
        mounted = null;
        constructor(parent, name, mode, rdev) {
          if (!parent) {
            parent = this;  // root node sets parent to itself
          }
          this.parent = parent;
          this.mount = parent.mount;
          this.id = FS.nextInode++;
          this.name = name;
          this.mode = mode;
          this.rdev = rdev;
          this.atime = this.mtime = this.ctime = Date.now();
        }
        get read() {
          return (this.mode & this.readMode) === this.readMode;
        }
        set read(val) {
          val ? this.mode |= this.readMode : this.mode &= ~this.readMode;
        }
        get write() {
          return (this.mode & this.writeMode) === this.writeMode;
        }
        set write(val) {
          val ? this.mode |= this.writeMode : this.mode &= ~this.writeMode;
        }
        get isFolder() {
          return FS.isDir(this.mode);
        }
        get isDevice() {
          return FS.isChrdev(this.mode);
        }
      },
  lookupPath(path, opts = {}) {
        if (!path) return { path: '', node: null };
        opts.follow_mount ??= true
  
        if (!PATH.isAbs(path)) {
          path = FS.cwd() + '/' + path;
        }
  
        // limit max consecutive symlinks to 40 (SYMLOOP_MAX).
        linkloop: for (var nlinks = 0; nlinks < 40; nlinks++) {
          // split the absolute path
          var parts = path.split('/').filter((p) => !!p && (p !== '.'));
  
          // start at the root
          var current = FS.root;
          var current_path = '/';
  
          for (var i = 0; i < parts.length; i++) {
            var islast = (i === parts.length-1);
            if (islast && opts.parent) {
              // stop resolving
              break;
            }
  
            if (parts[i] === '..') {
              current_path = PATH.dirname(current_path);
              current = current.parent;
              continue;
            }
  
            current_path = PATH.join2(current_path, parts[i]);
            try {
              current = FS.lookupNode(current, parts[i]);
            } catch (e) {
              // if noent_okay is true, suppress a ENOENT in the last component
              // and return an object with an undefined node. This is needed for
              // resolving symlinks in the path when creating a file.
              if ((e?.errno === 44) && islast && opts.noent_okay) {
                return { path: current_path };
              }
              throw e;
            }
  
            // jump to the mount's root node if this is a mountpoint
            if (FS.isMountpoint(current) && (!islast || opts.follow_mount)) {
              current = current.mounted.root;
            }
  
            // by default, lookupPath will not follow a symlink if it is the final path component.
            // setting opts.follow = true will override this behavior.
            if (FS.isLink(current.mode) && (!islast || opts.follow)) {
              if (!current.node_ops.readlink) {
                throw new FS.ErrnoError(52);
              }
              var link = current.node_ops.readlink(current);
              if (!PATH.isAbs(link)) {
                link = PATH.dirname(current_path) + '/' + link;
              }
              path = link + '/' + parts.slice(i + 1).join('/');
              continue linkloop;
            }
          }
          return { path: current_path, node: current };
        }
        throw new FS.ErrnoError(32);
      },
  getPath(node) {
        var path;
        while (true) {
          if (FS.isRoot(node)) {
            var mount = node.mount.mountpoint;
            if (!path) return mount;
            return mount[mount.length-1] !== '/' ? `${mount}/${path}` : mount + path;
          }
          path = path ? `${node.name}/${path}` : node.name;
          node = node.parent;
        }
      },
  hashName(parentid, name) {
        var hash = 0;
  
        for (var i = 0; i < name.length; i++) {
          hash = ((hash << 5) - hash + name.charCodeAt(i)) | 0;
        }
        return ((parentid + hash) >>> 0) % FS.nameTable.length;
      },
  hashAddNode(node) {
        var hash = FS.hashName(node.parent.id, node.name);
        node.name_next = FS.nameTable[hash];
        FS.nameTable[hash] = node;
      },
  hashRemoveNode(node) {
        var hash = FS.hashName(node.parent.id, node.name);
        if (FS.nameTable[hash] === node) {
          FS.nameTable[hash] = node.name_next;
        } else {
          var current = FS.nameTable[hash];
          while (current) {
            if (current.name_next === node) {
              current.name_next = node.name_next;
              break;
            }
            current = current.name_next;
          }
        }
      },
  lookupNode(parent, name) {
        var errCode = FS.mayLookup(parent);
        if (errCode) {
          throw new FS.ErrnoError(errCode);
        }
        var hash = FS.hashName(parent.id, name);
        for (var node = FS.nameTable[hash]; node; node = node.name_next) {
          var nodeName = node.name;
          if (node.parent.id === parent.id && nodeName === name) {
            return node;
          }
        }
        // if we failed to find it in the cache, call into the VFS
        return FS.lookup(parent, name);
      },
  createNode(parent, name, mode, rdev) {
        assert(typeof parent == 'object')
        var node = new FS.FSNode(parent, name, mode, rdev);
  
        FS.hashAddNode(node);
  
        return node;
      },
  destroyNode(node) {
        FS.hashRemoveNode(node);
      },
  isRoot(node) {
        return node === node.parent;
      },
  isMountpoint(node) {
        return !!node.mounted;
      },
  isFile(mode) {
        return (mode & 61440) === 32768;
      },
  isDir(mode) {
        return (mode & 61440) === 16384;
      },
  isLink(mode) {
        return (mode & 61440) === 40960;
      },
  isChrdev(mode) {
        return (mode & 61440) === 8192;
      },
  isBlkdev(mode) {
        return (mode & 61440) === 24576;
      },
  isFIFO(mode) {
        return (mode & 61440) === 4096;
      },
  isSocket(mode) {
        return (mode & 49152) === 49152;
      },
  flagsToPermissionString(flag) {
        var perms = ['r', 'w', 'rw'][flag & 3];
        if ((flag & 512)) {
          perms += 'w';
        }
        return perms;
      },
  nodePermissions(node, perms) {
        if (FS.ignorePermissions) {
          return 0;
        }
        // return 0 if any user, group or owner bits are set.
        if (perms.includes('r') && !(node.mode & 292)) {
          return 2;
        } else if (perms.includes('w') && !(node.mode & 146)) {
          return 2;
        } else if (perms.includes('x') && !(node.mode & 73)) {
          return 2;
        }
        return 0;
      },
  mayLookup(dir) {
        if (!FS.isDir(dir.mode)) return 54;
        var errCode = FS.nodePermissions(dir, 'x');
        if (errCode) return errCode;
        if (!dir.node_ops.lookup) return 2;
        return 0;
      },
  mayCreate(dir, name) {
        if (!FS.isDir(dir.mode)) {
          return 54;
        }
        try {
          var node = FS.lookupNode(dir, name);
          return 20;
        } catch (e) {
        }
        return FS.nodePermissions(dir, 'wx');
      },
  mayDelete(dir, name, isdir) {
        var node;
        try {
          node = FS.lookupNode(dir, name);
        } catch (e) {
          return e.errno;
        }
        var errCode = FS.nodePermissions(dir, 'wx');
        if (errCode) {
          return errCode;
        }
        if (isdir) {
          if (!FS.isDir(node.mode)) {
            return 54;
          }
          if (FS.isRoot(node) || FS.getPath(node) === FS.cwd()) {
            return 10;
          }
        } else {
          if (FS.isDir(node.mode)) {
            return 31;
          }
        }
        return 0;
      },
  mayOpen(node, flags) {
        if (!node) {
          return 44;
        }
        if (FS.isLink(node.mode)) {
          return 32;
        } else if (FS.isDir(node.mode)) {
          if (FS.flagsToPermissionString(flags) !== 'r' || // opening for write
              (flags & 512)) { // TODO: check for O_SEARCH? (== search for dir only)
            return 31;
          }
        }
        return FS.nodePermissions(node, FS.flagsToPermissionString(flags));
      },
  MAX_OPEN_FDS:4096,
  nextfd() {
        for (var fd = 0; fd <= FS.MAX_OPEN_FDS; fd++) {
          if (!FS.streams[fd]) {
            return fd;
          }
        }
        throw new FS.ErrnoError(33);
      },
  getStreamChecked(fd) {
        var stream = FS.getStream(fd);
        if (!stream) {
          throw new FS.ErrnoError(8);
        }
        return stream;
      },
  getStream:(fd) => FS.streams[fd],
  createStream(stream, fd = -1) {
        assert(fd >= -1);
  
        // clone it, so we can return an instance of FSStream
        stream = Object.assign(new FS.FSStream(), stream);
        if (fd == -1) {
          fd = FS.nextfd();
        }
        stream.fd = fd;
        FS.streams[fd] = stream;
        return stream;
      },
  closeStream(fd) {
        FS.streams[fd] = null;
      },
  dupStream(origStream, fd = -1) {
        var stream = FS.createStream(origStream, fd);
        stream.stream_ops?.dup?.(stream);
        return stream;
      },
  chrdev_stream_ops:{
  open(stream) {
          var device = FS.getDevice(stream.node.rdev);
          // override node's stream ops with the device's
          stream.stream_ops = device.stream_ops;
          // forward the open call
          stream.stream_ops.open?.(stream);
        },
  llseek() {
          throw new FS.ErrnoError(70);
        },
  },
  major:(dev) => ((dev) >> 8),
  minor:(dev) => ((dev) & 0xff),
  makedev:(ma, mi) => ((ma) << 8 | (mi)),
  registerDevice(dev, ops) {
        FS.devices[dev] = { stream_ops: ops };
      },
  getDevice:(dev) => FS.devices[dev],
  getMounts(mount) {
        var mounts = [];
        var check = [mount];
  
        while (check.length) {
          var m = check.pop();
  
          mounts.push(m);
  
          check.push(...m.mounts);
        }
  
        return mounts;
      },
  syncfs(populate, callback) {
        if (typeof populate == 'function') {
          callback = populate;
          populate = false;
        }
  
        FS.syncFSRequests++;
  
        if (FS.syncFSRequests > 1) {
          err(`warning: ${FS.syncFSRequests} FS.syncfs operations in flight at once, probably just doing extra work`);
        }
  
        var mounts = FS.getMounts(FS.root.mount);
        var completed = 0;
  
        function doCallback(errCode) {
          assert(FS.syncFSRequests > 0);
          FS.syncFSRequests--;
          return callback(errCode);
        }
  
        function done(errCode) {
          if (errCode) {
            if (!done.errored) {
              done.errored = true;
              return doCallback(errCode);
            }
            return;
          }
          if (++completed >= mounts.length) {
            doCallback(null);
          }
        };
  
        // sync all mounts
        mounts.forEach((mount) => {
          if (!mount.type.syncfs) {
            return done(null);
          }
          mount.type.syncfs(mount, populate, done);
        });
      },
  mount(type, opts, mountpoint) {
        if (typeof type == 'string') {
          // The filesystem was not included, and instead we have an error
          // message stored in the variable.
          throw type;
        }
        var root = mountpoint === '/';
        var pseudo = !mountpoint;
        var node;
  
        if (root && FS.root) {
          throw new FS.ErrnoError(10);
        } else if (!root && !pseudo) {
          var lookup = FS.lookupPath(mountpoint, { follow_mount: false });
  
          mountpoint = lookup.path;  // use the absolute path
          node = lookup.node;
  
          if (FS.isMountpoint(node)) {
            throw new FS.ErrnoError(10);
          }
  
          if (!FS.isDir(node.mode)) {
            throw new FS.ErrnoError(54);
          }
        }
  
        var mount = {
          type,
          opts,
          mountpoint,
          mounts: []
        };
  
        // create a root node for the fs
        var mountRoot = type.mount(mount);
        mountRoot.mount = mount;
        mount.root = mountRoot;
  
        if (root) {
          FS.root = mountRoot;
        } else if (node) {
          // set as a mountpoint
          node.mounted = mount;
  
          // add the new mount to the current mount's children
          if (node.mount) {
            node.mount.mounts.push(mount);
          }
        }
  
        return mountRoot;
      },
  unmount(mountpoint) {
        var lookup = FS.lookupPath(mountpoint, { follow_mount: false });
  
        if (!FS.isMountpoint(lookup.node)) {
          throw new FS.ErrnoError(28);
        }
  
        // destroy the nodes for this mount, and all its child mounts
        var node = lookup.node;
        var mount = node.mounted;
        var mounts = FS.getMounts(mount);
  
        Object.keys(FS.nameTable).forEach((hash) => {
          var current = FS.nameTable[hash];
  
          while (current) {
            var next = current.name_next;
  
            if (mounts.includes(current.mount)) {
              FS.destroyNode(current);
            }
  
            current = next;
          }
        });
  
        // no longer a mountpoint
        node.mounted = null;
  
        // remove this mount from the child mounts
        var idx = node.mount.mounts.indexOf(mount);
        assert(idx !== -1);
        node.mount.mounts.splice(idx, 1);
      },
  lookup(parent, name) {
        return parent.node_ops.lookup(parent, name);
      },
  mknod(path, mode, dev) {
        var lookup = FS.lookupPath(path, { parent: true });
        var parent = lookup.node;
        var name = PATH.basename(path);
        if (!name || name === '.' || name === '..') {
          throw new FS.ErrnoError(28);
        }
        var errCode = FS.mayCreate(parent, name);
        if (errCode) {
          throw new FS.ErrnoError(errCode);
        }
        if (!parent.node_ops.mknod) {
          throw new FS.ErrnoError(63);
        }
        return parent.node_ops.mknod(parent, name, mode, dev);
      },
  statfs(path) {
  
        // NOTE: None of the defaults here are true. We're just returning safe and
        //       sane values.
        var rtn = {
          bsize: 4096,
          frsize: 4096,
          blocks: 1e6,
          bfree: 5e5,
          bavail: 5e5,
          files: FS.nextInode,
          ffree: FS.nextInode - 1,
          fsid: 42,
          flags: 2,
          namelen: 255,
        };
  
        var parent = FS.lookupPath(path, {follow: true}).node;
        if (parent?.node_ops.statfs) {
          Object.assign(rtn, parent.node_ops.statfs(parent.mount.opts.root));
        }
        return rtn;
      },
  create(path, mode = 0o666) {
        mode &= 4095;
        mode |= 32768;
        return FS.mknod(path, mode, 0);
      },
  mkdir(path, mode = 0o777) {
        mode &= 511 | 512;
        mode |= 16384;
        return FS.mknod(path, mode, 0);
      },
  mkdirTree(path, mode) {
        var dirs = path.split('/');
        var d = '';
        for (var i = 0; i < dirs.length; ++i) {
          if (!dirs[i]) continue;
          d += '/' + dirs[i];
          try {
            FS.mkdir(d, mode);
          } catch(e) {
            if (e.errno != 20) throw e;
          }
        }
      },
  mkdev(path, mode, dev) {
        if (typeof dev == 'undefined') {
          dev = mode;
          mode = 0o666;
        }
        mode |= 8192;
        return FS.mknod(path, mode, dev);
      },
  symlink(oldpath, newpath) {
        if (!PATH_FS.resolve(oldpath)) {
          throw new FS.ErrnoError(44);
        }
        var lookup = FS.lookupPath(newpath, { parent: true });
        var parent = lookup.node;
        if (!parent) {
          throw new FS.ErrnoError(44);
        }
        var newname = PATH.basename(newpath);
        var errCode = FS.mayCreate(parent, newname);
        if (errCode) {
          throw new FS.ErrnoError(errCode);
        }
        if (!parent.node_ops.symlink) {
          throw new FS.ErrnoError(63);
        }
        return parent.node_ops.symlink(parent, newname, oldpath);
      },
  rename(old_path, new_path) {
        var old_dirname = PATH.dirname(old_path);
        var new_dirname = PATH.dirname(new_path);
        var old_name = PATH.basename(old_path);
        var new_name = PATH.basename(new_path);
        // parents must exist
        var lookup, old_dir, new_dir;
  
        // let the errors from non existent directories percolate up
        lookup = FS.lookupPath(old_path, { parent: true });
        old_dir = lookup.node;
        lookup = FS.lookupPath(new_path, { parent: true });
        new_dir = lookup.node;
  
        if (!old_dir || !new_dir) throw new FS.ErrnoError(44);
        // need to be part of the same mount
        if (old_dir.mount !== new_dir.mount) {
          throw new FS.ErrnoError(75);
        }
        // source must exist
        var old_node = FS.lookupNode(old_dir, old_name);
        // old path should not be an ancestor of the new path
        var relative = PATH_FS.relative(old_path, new_dirname);
        if (relative.charAt(0) !== '.') {
          throw new FS.ErrnoError(28);
        }
        // new path should not be an ancestor of the old path
        relative = PATH_FS.relative(new_path, old_dirname);
        if (relative.charAt(0) !== '.') {
          throw new FS.ErrnoError(55);
        }
        // see if the new path already exists
        var new_node;
        try {
          new_node = FS.lookupNode(new_dir, new_name);
        } catch (e) {
          // not fatal
        }
        // early out if nothing needs to change
        if (old_node === new_node) {
          return;
        }
        // we'll need to delete the old entry
        var isdir = FS.isDir(old_node.mode);
        var errCode = FS.mayDelete(old_dir, old_name, isdir);
        if (errCode) {
          throw new FS.ErrnoError(errCode);
        }
        // need delete permissions if we'll be overwriting.
        // need create permissions if new doesn't already exist.
        errCode = new_node ?
          FS.mayDelete(new_dir, new_name, isdir) :
          FS.mayCreate(new_dir, new_name);
        if (errCode) {
          throw new FS.ErrnoError(errCode);
        }
        if (!old_dir.node_ops.rename) {
          throw new FS.ErrnoError(63);
        }
        if (FS.isMountpoint(old_node) || (new_node && FS.isMountpoint(new_node))) {
          throw new FS.ErrnoError(10);
        }
        // if we are going to change the parent, check write permissions
        if (new_dir !== old_dir) {
          errCode = FS.nodePermissions(old_dir, 'w');
          if (errCode) {
            throw new FS.ErrnoError(errCode);
          }
        }
        // remove the node from the lookup hash
        FS.hashRemoveNode(old_node);
        // do the underlying fs rename
        try {
          old_dir.node_ops.rename(old_node, new_dir, new_name);
          // update old node (we do this here to avoid each backend
          // needing to)
          old_node.parent = new_dir;
        } catch (e) {
          throw e;
        } finally {
          // add the node back to the hash (in case node_ops.rename
          // changed its name)
          FS.hashAddNode(old_node);
        }
      },
  rmdir(path) {
        var lookup = FS.lookupPath(path, { parent: true });
        var parent = lookup.node;
        var name = PATH.basename(path);
        var node = FS.lookupNode(parent, name);
        var errCode = FS.mayDelete(parent, name, true);
        if (errCode) {
          throw new FS.ErrnoError(errCode);
        }
        if (!parent.node_ops.rmdir) {
          throw new FS.ErrnoError(63);
        }
        if (FS.isMountpoint(node)) {
          throw new FS.ErrnoError(10);
        }
        parent.node_ops.rmdir(parent, name);
        FS.destroyNode(node);
      },
  readdir(path) {
        var lookup = FS.lookupPath(path, { follow: true });
        var node = lookup.node;
        if (!node.node_ops.readdir) {
          throw new FS.ErrnoError(54);
        }
        return node.node_ops.readdir(node);
      },
  unlink(path) {
        var lookup = FS.lookupPath(path, { parent: true });
        var parent = lookup.node;
        if (!parent) {
          throw new FS.ErrnoError(44);
        }
        var name = PATH.basename(path);
        var node = FS.lookupNode(parent, name);
        var errCode = FS.mayDelete(parent, name, false);
        if (errCode) {
          // According to POSIX, we should map EISDIR to EPERM, but
          // we instead do what Linux does (and we must, as we use
          // the musl linux libc).
          throw new FS.ErrnoError(errCode);
        }
        if (!parent.node_ops.unlink) {
          throw new FS.ErrnoError(63);
        }
        if (FS.isMountpoint(node)) {
          throw new FS.ErrnoError(10);
        }
        parent.node_ops.unlink(parent, name);
        FS.destroyNode(node);
      },
  readlink(path) {
        var lookup = FS.lookupPath(path);
        var link = lookup.node;
        if (!link) {
          throw new FS.ErrnoError(44);
        }
        if (!link.node_ops.readlink) {
          throw new FS.ErrnoError(28);
        }
        return link.node_ops.readlink(link);
      },
  stat(path, dontFollow) {
        var lookup = FS.lookupPath(path, { follow: !dontFollow });
        var node = lookup.node;
        if (!node) {
          throw new FS.ErrnoError(44);
        }
        if (!node.node_ops.getattr) {
          throw new FS.ErrnoError(63);
        }
        return node.node_ops.getattr(node);
      },
  lstat(path) {
        return FS.stat(path, true);
      },
  chmod(path, mode, dontFollow) {
        var node;
        if (typeof path == 'string') {
          var lookup = FS.lookupPath(path, { follow: !dontFollow });
          node = lookup.node;
        } else {
          node = path;
        }
        if (!node.node_ops.setattr) {
          throw new FS.ErrnoError(63);
        }
        node.node_ops.setattr(node, {
          mode: (mode & 4095) | (node.mode & ~4095),
          ctime: Date.now()
        });
      },
  lchmod(path, mode) {
        FS.chmod(path, mode, true);
      },
  fchmod(fd, mode) {
        var stream = FS.getStreamChecked(fd);
        FS.chmod(stream.node, mode);
      },
  chown(path, uid, gid, dontFollow) {
        var node;
        if (typeof path == 'string') {
          var lookup = FS.lookupPath(path, { follow: !dontFollow });
          node = lookup.node;
        } else {
          node = path;
        }
        if (!node.node_ops.setattr) {
          throw new FS.ErrnoError(63);
        }
        node.node_ops.setattr(node, {
          timestamp: Date.now()
          // we ignore the uid / gid for now
        });
      },
  lchown(path, uid, gid) {
        FS.chown(path, uid, gid, true);
      },
  fchown(fd, uid, gid) {
        var stream = FS.getStreamChecked(fd);
        FS.chown(stream.node, uid, gid);
      },
  truncate(path, len) {
        if (len < 0) {
          throw new FS.ErrnoError(28);
        }
        var node;
        if (typeof path == 'string') {
          var lookup = FS.lookupPath(path, { follow: true });
          node = lookup.node;
        } else {
          node = path;
        }
        if (!node.node_ops.setattr) {
          throw new FS.ErrnoError(63);
        }
        if (FS.isDir(node.mode)) {
          throw new FS.ErrnoError(31);
        }
        if (!FS.isFile(node.mode)) {
          throw new FS.ErrnoError(28);
        }
        var errCode = FS.nodePermissions(node, 'w');
        if (errCode) {
          throw new FS.ErrnoError(errCode);
        }
        node.node_ops.setattr(node, {
          size: len,
          timestamp: Date.now()
        });
      },
  ftruncate(fd, len) {
        var stream = FS.getStreamChecked(fd);
        if ((stream.flags & 2097155) === 0) {
          throw new FS.ErrnoError(28);
        }
        FS.truncate(stream.node, len);
      },
  utime(path, atime, mtime) {
        var lookup = FS.lookupPath(path, { follow: true });
        var node = lookup.node;
        node.node_ops.setattr(node, {
          atime: atime,
          mtime: mtime
        });
      },
  open(path, flags, mode = 0o666) {
        if (path === "") {
          throw new FS.ErrnoError(44);
        }
        flags = typeof flags == 'string' ? FS_modeStringToFlags(flags) : flags;
        if ((flags & 64)) {
          mode = (mode & 4095) | 32768;
        } else {
          mode = 0;
        }
        var node;
        if (typeof path == 'object') {
          node = path;
        } else {
          // noent_okay makes it so that if the final component of the path
          // doesn't exist, lookupPath returns `node: undefined`. `path` will be
          // updated to point to the target of all symlinks.
          var lookup = FS.lookupPath(path, {
            follow: !(flags & 131072),
            noent_okay: true
          });
          node = lookup.node;
          path = lookup.path;
        }
        // perhaps we need to create the node
        var created = false;
        if ((flags & 64)) {
          if (node) {
            // if O_CREAT and O_EXCL are set, error out if the node already exists
            if ((flags & 128)) {
              throw new FS.ErrnoError(20);
            }
          } else {
            // node doesn't exist, try to create it
            node = FS.mknod(path, mode, 0);
            created = true;
          }
        }
        if (!node) {
          throw new FS.ErrnoError(44);
        }
        // can't truncate a device
        if (FS.isChrdev(node.mode)) {
          flags &= ~512;
        }
        // if asked only for a directory, then this must be one
        if ((flags & 65536) && !FS.isDir(node.mode)) {
          throw new FS.ErrnoError(54);
        }
        // check permissions, if this is not a file we just created now (it is ok to
        // create and write to a file with read-only permissions; it is read-only
        // for later use)
        if (!created) {
          var errCode = FS.mayOpen(node, flags);
          if (errCode) {
            throw new FS.ErrnoError(errCode);
          }
        }
        // do truncation if necessary
        if ((flags & 512) && !created) {
          FS.truncate(node, 0);
        }
        // we've already handled these, don't pass down to the underlying vfs
        flags &= ~(128 | 512 | 131072);
  
        // register the stream with the filesystem
        var stream = FS.createStream({
          node,
          path: FS.getPath(node),  // we want the absolute path to the node
          flags,
          seekable: true,
          position: 0,
          stream_ops: node.stream_ops,
          // used by the file family libc calls (fopen, fwrite, ferror, etc.)
          ungotten: [],
          error: false
        });
        // call the new stream's open function
        if (stream.stream_ops.open) {
          stream.stream_ops.open(stream);
        }
        if (Module['logReadFiles'] && !(flags & 1)) {
          if (!(path in FS.readFiles)) {
            FS.readFiles[path] = 1;
          }
        }
        return stream;
      },
  close(stream) {
        if (FS.isClosed(stream)) {
          throw new FS.ErrnoError(8);
        }
        if (stream.getdents) stream.getdents = null; // free readdir state
        try {
          if (stream.stream_ops.close) {
            stream.stream_ops.close(stream);
          }
        } catch (e) {
          throw e;
        } finally {
          FS.closeStream(stream.fd);
        }
        stream.fd = null;
      },
  isClosed(stream) {
        return stream.fd === null;
      },
  llseek(stream, offset, whence) {
        if (FS.isClosed(stream)) {
          throw new FS.ErrnoError(8);
        }
        if (!stream.seekable || !stream.stream_ops.llseek) {
          throw new FS.ErrnoError(70);
        }
        if (whence != 0 && whence != 1 && whence != 2) {
          throw new FS.ErrnoError(28);
        }
        stream.position = stream.stream_ops.llseek(stream, offset, whence);
        stream.ungotten = [];
        return stream.position;
      },
  read(stream, buffer, offset, length, position) {
        assert(offset >= 0);
        if (length < 0 || position < 0) {
          throw new FS.ErrnoError(28);
        }
        if (FS.isClosed(stream)) {
          throw new FS.ErrnoError(8);
        }
        if ((stream.flags & 2097155) === 1) {
          throw new FS.ErrnoError(8);
        }
        if (FS.isDir(stream.node.mode)) {
          throw new FS.ErrnoError(31);
        }
        if (!stream.stream_ops.read) {
          throw new FS.ErrnoError(28);
        }
        var seeking = typeof position != 'undefined';
        if (!seeking) {
          position = stream.position;
        } else if (!stream.seekable) {
          throw new FS.ErrnoError(70);
        }
        var bytesRead = stream.stream_ops.read(stream, buffer, offset, length, position);
        if (!seeking) stream.position += bytesRead;
        return bytesRead;
      },
  write(stream, buffer, offset, length, position, canOwn) {
        assert(offset >= 0);
        if (length < 0 || position < 0) {
          throw new FS.ErrnoError(28);
        }
        if (FS.isClosed(stream)) {
          throw new FS.ErrnoError(8);
        }
        if ((stream.flags & 2097155) === 0) {
          throw new FS.ErrnoError(8);
        }
        if (FS.isDir(stream.node.mode)) {
          throw new FS.ErrnoError(31);
        }
        if (!stream.stream_ops.write) {
          throw new FS.ErrnoError(28);
        }
        if (stream.seekable && stream.flags & 1024) {
          // seek to the end before writing in append mode
          FS.llseek(stream, 0, 2);
        }
        var seeking = typeof position != 'undefined';
        if (!seeking) {
          position = stream.position;
        } else if (!stream.seekable) {
          throw new FS.ErrnoError(70);
        }
        var bytesWritten = stream.stream_ops.write(stream, buffer, offset, length, position, canOwn);
        if (!seeking) stream.position += bytesWritten;
        return bytesWritten;
      },
  allocate(stream, offset, length) {
        if (FS.isClosed(stream)) {
          throw new FS.ErrnoError(8);
        }
        if (offset < 0 || length <= 0) {
          throw new FS.ErrnoError(28);
        }
        if ((stream.flags & 2097155) === 0) {
          throw new FS.ErrnoError(8);
        }
        if (!FS.isFile(stream.node.mode) && !FS.isDir(stream.node.mode)) {
          throw new FS.ErrnoError(43);
        }
        if (!stream.stream_ops.allocate) {
          throw new FS.ErrnoError(138);
        }
        stream.stream_ops.allocate(stream, offset, length);
      },
  mmap(stream, length, position, prot, flags) {
        // User requests writing to file (prot & PROT_WRITE != 0).
        // Checking if we have permissions to write to the file unless
        // MAP_PRIVATE flag is set. According to POSIX spec it is possible
        // to write to file opened in read-only mode with MAP_PRIVATE flag,
        // as all modifications will be visible only in the memory of
        // the current process.
        if ((prot & 2) !== 0
            && (flags & 2) === 0
            && (stream.flags & 2097155) !== 2) {
          throw new FS.ErrnoError(2);
        }
        if ((stream.flags & 2097155) === 1) {
          throw new FS.ErrnoError(2);
        }
        if (!stream.stream_ops.mmap) {
          throw new FS.ErrnoError(43);
        }
        if (!length) {
          throw new FS.ErrnoError(28);
        }
        return stream.stream_ops.mmap(stream, length, position, prot, flags);
      },
  msync(stream, buffer, offset, length, mmapFlags) {
        assert(offset >= 0);
        if (!stream.stream_ops.msync) {
          return 0;
        }
        return stream.stream_ops.msync(stream, buffer, offset, length, mmapFlags);
      },
  ioctl(stream, cmd, arg) {
        if (!stream.stream_ops.ioctl) {
          throw new FS.ErrnoError(59);
        }
        return stream.stream_ops.ioctl(stream, cmd, arg);
      },
  readFile(path, opts = {}) {
        opts.flags = opts.flags || 0;
        opts.encoding = opts.encoding || 'binary';
        if (opts.encoding !== 'utf8' && opts.encoding !== 'binary') {
          throw new Error(`Invalid encoding type "${opts.encoding}"`);
        }
        var ret;
        var stream = FS.open(path, opts.flags);
        var stat = FS.stat(path);
        var length = stat.size;
        var buf = new Uint8Array(length);
        FS.read(stream, buf, 0, length, 0);
        if (opts.encoding === 'utf8') {
          ret = UTF8ArrayToString(buf);
        } else if (opts.encoding === 'binary') {
          ret = buf;
        }
        FS.close(stream);
        return ret;
      },
  writeFile(path, data, opts = {}) {
        opts.flags = opts.flags || 577;
        var stream = FS.open(path, opts.flags, opts.mode);
        if (typeof data == 'string') {
          var buf = new Uint8Array(lengthBytesUTF8(data)+1);
          var actualNumBytes = stringToUTF8Array(data, buf, 0, buf.length);
          FS.write(stream, buf, 0, actualNumBytes, undefined, opts.canOwn);
        } else if (ArrayBuffer.isView(data)) {
          FS.write(stream, data, 0, data.byteLength, undefined, opts.canOwn);
        } else {
          throw new Error('Unsupported data type');
        }
        FS.close(stream);
      },
  cwd:() => FS.currentPath,
  chdir(path) {
        var lookup = FS.lookupPath(path, { follow: true });
        if (lookup.node === null) {
          throw new FS.ErrnoError(44);
        }
        if (!FS.isDir(lookup.node.mode)) {
          throw new FS.ErrnoError(54);
        }
        var errCode = FS.nodePermissions(lookup.node, 'x');
        if (errCode) {
          throw new FS.ErrnoError(errCode);
        }
        FS.currentPath = lookup.path;
      },
  createDefaultDirectories() {
        FS.mkdir('/tmp');
        FS.mkdir('/home');
        FS.mkdir('/home/web_user');
      },
  createDefaultDevices() {
        // create /dev
        FS.mkdir('/dev');
        // setup /dev/null
        FS.registerDevice(FS.makedev(1, 3), {
          read: () => 0,
          write: (stream, buffer, offset, length, pos) => length,
          llseek: () => 0,
        });
        FS.mkdev('/dev/null', FS.makedev(1, 3));
        // setup /dev/tty and /dev/tty1
        // stderr needs to print output using err() rather than out()
        // so we register a second tty just for it.
        TTY.register(FS.makedev(5, 0), TTY.default_tty_ops);
        TTY.register(FS.makedev(6, 0), TTY.default_tty1_ops);
        FS.mkdev('/dev/tty', FS.makedev(5, 0));
        FS.mkdev('/dev/tty1', FS.makedev(6, 0));
        // setup /dev/[u]random
        // use a buffer to avoid overhead of individual crypto calls per byte
        var randomBuffer = new Uint8Array(1024), randomLeft = 0;
        var randomByte = () => {
          if (randomLeft === 0) {
            randomLeft = randomFill(randomBuffer).byteLength;
          }
          return randomBuffer[--randomLeft];
        };
        FS.createDevice('/dev', 'random', randomByte);
        FS.createDevice('/dev', 'urandom', randomByte);
        // we're not going to emulate the actual shm device,
        // just create the tmp dirs that reside in it commonly
        FS.mkdir('/dev/shm');
        FS.mkdir('/dev/shm/tmp');
      },
  createSpecialDirectories() {
        // create /proc/self/fd which allows /proc/self/fd/6 => readlink gives the
        // name of the stream for fd 6 (see test_unistd_ttyname)
        FS.mkdir('/proc');
        var proc_self = FS.mkdir('/proc/self');
        FS.mkdir('/proc/self/fd');
        FS.mount({
          mount() {
            var node = FS.createNode(proc_self, 'fd', 16895, 73);
            node.stream_ops = {
              llseek: MEMFS.stream_ops.llseek,
            };
            node.node_ops = {
              lookup(parent, name) {
                var fd = +name;
                var stream = FS.getStreamChecked(fd);
                var ret = {
                  parent: null,
                  mount: { mountpoint: 'fake' },
                  node_ops: { readlink: () => stream.path },
                  id: fd + 1,
                };
                ret.parent = ret; // make it look like a simple root node
                return ret;
              },
              readdir() {
                return Array.from(FS.streams.entries())
                  .filter(([k, v]) => v)
                  .map(([k, v]) => k.toString());
              }
            };
            return node;
          }
        }, {}, '/proc/self/fd');
      },
  createStandardStreams(input, output, error) {
        // TODO deprecate the old functionality of a single
        // input / output callback and that utilizes FS.createDevice
        // and instead require a unique set of stream ops
  
        // by default, we symlink the standard streams to the
        // default tty devices. however, if the standard streams
        // have been overwritten we create a unique device for
        // them instead.
        if (input) {
          FS.createDevice('/dev', 'stdin', input);
        } else {
          FS.symlink('/dev/tty', '/dev/stdin');
        }
        if (output) {
          FS.createDevice('/dev', 'stdout', null, output);
        } else {
          FS.symlink('/dev/tty', '/dev/stdout');
        }
        if (error) {
          FS.createDevice('/dev', 'stderr', null, error);
        } else {
          FS.symlink('/dev/tty1', '/dev/stderr');
        }
  
        // open default streams for the stdin, stdout and stderr devices
        var stdin = FS.open('/dev/stdin', 0);
        var stdout = FS.open('/dev/stdout', 1);
        var stderr = FS.open('/dev/stderr', 1);
        assert(stdin.fd === 0, `invalid handle for stdin (${stdin.fd})`);
        assert(stdout.fd === 1, `invalid handle for stdout (${stdout.fd})`);
        assert(stderr.fd === 2, `invalid handle for stderr (${stderr.fd})`);
      },
  staticInit() {
        FS.nameTable = new Array(4096);
  
        FS.mount(MEMFS, {}, '/');
  
        FS.createDefaultDirectories();
        FS.createDefaultDevices();
        FS.createSpecialDirectories();
  
        FS.filesystems = {
          'MEMFS': MEMFS,
        };
      },
  init(input, output, error) {
        assert(!FS.initialized, 'FS.init was previously called. If you want to initialize later with custom parameters, remove any earlier calls (note that one is automatically added to the generated code)');
        FS.initialized = true;
  
        // Allow Module.stdin etc. to provide defaults, if none explicitly passed to us here
        input ??= Module['stdin'];
        output ??= Module['stdout'];
        error ??= Module['stderr'];
  
        FS.createStandardStreams(input, output, error);
      },
  quit() {
        FS.initialized = false;
        // force-flush all streams, so we get musl std streams printed out
        _fflush(0);
        // close all of our streams
        for (var i = 0; i < FS.streams.length; i++) {
          var stream = FS.streams[i];
          if (!stream) {
            continue;
          }
          FS.close(stream);
        }
      },
  findObject(path, dontResolveLastLink) {
        var ret = FS.analyzePath(path, dontResolveLastLink);
        if (!ret.exists) {
          return null;
        }
        return ret.object;
      },
  analyzePath(path, dontResolveLastLink) {
        // operate from within the context of the symlink's target
        try {
          var lookup = FS.lookupPath(path, { follow: !dontResolveLastLink });
          path = lookup.path;
        } catch (e) {
        }
        var ret = {
          isRoot: false, exists: false, error: 0, name: null, path: null, object: null,
          parentExists: false, parentPath: null, parentObject: null
        };
        try {
          var lookup = FS.lookupPath(path, { parent: true });
          ret.parentExists = true;
          ret.parentPath = lookup.path;
          ret.parentObject = lookup.node;
          ret.name = PATH.basename(path);
          lookup = FS.lookupPath(path, { follow: !dontResolveLastLink });
          ret.exists = true;
          ret.path = lookup.path;
          ret.object = lookup.node;
          ret.name = lookup.node.name;
          ret.isRoot = lookup.path === '/';
        } catch (e) {
          ret.error = e.errno;
        };
        return ret;
      },
  createPath(parent, path, canRead, canWrite) {
        parent = typeof parent == 'string' ? parent : FS.getPath(parent);
        var parts = path.split('/').reverse();
        while (parts.length) {
          var part = parts.pop();
          if (!part) continue;
          var current = PATH.join2(parent, part);
          try {
            FS.mkdir(current);
          } catch (e) {
            // ignore EEXIST
          }
          parent = current;
        }
        return current;
      },
  createFile(parent, name, properties, canRead, canWrite) {
        var path = PATH.join2(typeof parent == 'string' ? parent : FS.getPath(parent), name);
        var mode = FS_getMode(canRead, canWrite);
        return FS.create(path, mode);
      },
  createDataFile(parent, name, data, canRead, canWrite, canOwn) {
        var path = name;
        if (parent) {
          parent = typeof parent == 'string' ? parent : FS.getPath(parent);
          path = name ? PATH.join2(parent, name) : parent;
        }
        var mode = FS_getMode(canRead, canWrite);
        var node = FS.create(path, mode);
        if (data) {
          if (typeof data == 'string') {
            var arr = new Array(data.length);
            for (var i = 0, len = data.length; i < len; ++i) arr[i] = data.charCodeAt(i);
            data = arr;
          }
          // make sure we can write to the file
          FS.chmod(node, mode | 146);
          var stream = FS.open(node, 577);
          FS.write(stream, data, 0, data.length, 0, canOwn);
          FS.close(stream);
          FS.chmod(node, mode);
        }
      },
  createDevice(parent, name, input, output) {
        var path = PATH.join2(typeof parent == 'string' ? parent : FS.getPath(parent), name);
        var mode = FS_getMode(!!input, !!output);
        FS.createDevice.major ??= 64;
        var dev = FS.makedev(FS.createDevice.major++, 0);
        // Create a fake device that a set of stream ops to emulate
        // the old behavior.
        FS.registerDevice(dev, {
          open(stream) {
            stream.seekable = false;
          },
          close(stream) {
            // flush any pending line data
            if (output?.buffer?.length) {
              output(10);
            }
          },
          read(stream, buffer, offset, length, pos /* ignored */) {
            var bytesRead = 0;
            for (var i = 0; i < length; i++) {
              var result;
              try {
                result = input();
              } catch (e) {
                throw new FS.ErrnoError(29);
              }
              if (result === undefined && bytesRead === 0) {
                throw new FS.ErrnoError(6);
              }
              if (result === null || result === undefined) break;
              bytesRead++;
              buffer[offset+i] = result;
            }
            if (bytesRead) {
              stream.node.atime = Date.now();
            }
            return bytesRead;
          },
          write(stream, buffer, offset, length, pos) {
            for (var i = 0; i < length; i++) {
              try {
                output(buffer[offset+i]);
              } catch (e) {
                throw new FS.ErrnoError(29);
              }
            }
            if (length) {
              stream.node.mtime = stream.node.ctime = Date.now();
            }
            return i;
          }
        });
        return FS.mkdev(path, mode, dev);
      },
  forceLoadFile(obj) {
        if (obj.isDevice || obj.isFolder || obj.link || obj.contents) return true;
        if (typeof XMLHttpRequest != 'undefined') {
          throw new Error("Lazy loading should have been performed (contents set) in createLazyFile, but it was not. Lazy loading only works in web workers. Use --embed-file or --preload-file in emcc on the main thread.");
        } else { // Command-line.
          try {
            obj.contents = readBinary(obj.url);
            obj.usedBytes = obj.contents.length;
          } catch (e) {
            throw new FS.ErrnoError(29);
          }
        }
      },
  createLazyFile(parent, name, url, canRead, canWrite) {
        // Lazy chunked Uint8Array (implements get and length from Uint8Array).
        // Actual getting is abstracted away for eventual reuse.
        class LazyUint8Array {
          lengthKnown = false;
          chunks = []; // Loaded chunks. Index is the chunk number
          get(idx) {
            if (idx > this.length-1 || idx < 0) {
              return undefined;
            }
            var chunkOffset = idx % this.chunkSize;
            var chunkNum = (idx / this.chunkSize)|0;
            return this.getter(chunkNum)[chunkOffset];
          }
          setDataGetter(getter) {
            this.getter = getter;
          }
          cacheLength() {
            // Find length
            var xhr = new XMLHttpRequest();
            xhr.open('HEAD', url, false);
            xhr.send(null);
            if (!(xhr.status >= 200 && xhr.status < 300 || xhr.status === 304)) throw new Error("Couldn't load " + url + ". Status: " + xhr.status);
            var datalength = Number(xhr.getResponseHeader("Content-length"));
            var header;
            var hasByteServing = (header = xhr.getResponseHeader("Accept-Ranges")) && header === "bytes";
            var usesGzip = (header = xhr.getResponseHeader("Content-Encoding")) && header === "gzip";
  
            var chunkSize = 1024*1024; // Chunk size in bytes
  
            if (!hasByteServing) chunkSize = datalength;
  
            // Function to get a range from the remote URL.
            var doXHR = (from, to) => {
              if (from > to) throw new Error("invalid range (" + from + ", " + to + ") or no bytes requested!");
              if (to > datalength-1) throw new Error("only " + datalength + " bytes available! programmer error!");
  
              // TODO: Use mozResponseArrayBuffer, responseStream, etc. if available.
              var xhr = new XMLHttpRequest();
              xhr.open('GET', url, false);
              if (datalength !== chunkSize) xhr.setRequestHeader("Range", "bytes=" + from + "-" + to);
  
              // Some hints to the browser that we want binary data.
              xhr.responseType = 'arraybuffer';
              if (xhr.overrideMimeType) {
                xhr.overrideMimeType('text/plain; charset=x-user-defined');
              }
  
              xhr.send(null);
              if (!(xhr.status >= 200 && xhr.status < 300 || xhr.status === 304)) throw new Error("Couldn't load " + url + ". Status: " + xhr.status);
              if (xhr.response !== undefined) {
                return new Uint8Array(/** @type{Array<number>} */(xhr.response || []));
              }
              return intArrayFromString(xhr.responseText || '', true);
            };
            var lazyArray = this;
            lazyArray.setDataGetter((chunkNum) => {
              var start = chunkNum * chunkSize;
              var end = (chunkNum+1) * chunkSize - 1; // including this byte
              end = Math.min(end, datalength-1); // if datalength-1 is selected, this is the last block
              if (typeof lazyArray.chunks[chunkNum] == 'undefined') {
                lazyArray.chunks[chunkNum] = doXHR(start, end);
              }
              if (typeof lazyArray.chunks[chunkNum] == 'undefined') throw new Error('doXHR failed!');
              return lazyArray.chunks[chunkNum];
            });
  
            if (usesGzip || !datalength) {
              // if the server uses gzip or doesn't supply the length, we have to download the whole file to get the (uncompressed) length
              chunkSize = datalength = 1; // this will force getter(0)/doXHR do download the whole file
              datalength = this.getter(0).length;
              chunkSize = datalength;
              out("LazyFiles on gzip forces download of the whole file when length is accessed");
            }
  
            this._length = datalength;
            this._chunkSize = chunkSize;
            this.lengthKnown = true;
          }
          get length() {
            if (!this.lengthKnown) {
              this.cacheLength();
            }
            return this._length;
          }
          get chunkSize() {
            if (!this.lengthKnown) {
              this.cacheLength();
            }
            return this._chunkSize;
          }
        }
  
        if (typeof XMLHttpRequest != 'undefined') {
          if (!ENVIRONMENT_IS_WORKER) throw 'Cannot do synchronous binary XHRs outside webworkers in modern browsers. Use --embed-file or --preload-file in emcc';
          var lazyArray = new LazyUint8Array();
          var properties = { isDevice: false, contents: lazyArray };
        } else {
          var properties = { isDevice: false, url: url };
        }
  
        var node = FS.createFile(parent, name, properties, canRead, canWrite);
        // This is a total hack, but I want to get this lazy file code out of the
        // core of MEMFS. If we want to keep this lazy file concept I feel it should
        // be its own thin LAZYFS proxying calls to MEMFS.
        if (properties.contents) {
          node.contents = properties.contents;
        } else if (properties.url) {
          node.contents = null;
          node.url = properties.url;
        }
        // Add a function that defers querying the file size until it is asked the first time.
        Object.defineProperties(node, {
          usedBytes: {
            get: function() { return this.contents.length; }
          }
        });
        // override each stream op with one that tries to force load the lazy file first
        var stream_ops = {};
        var keys = Object.keys(node.stream_ops);
        keys.forEach((key) => {
          var fn = node.stream_ops[key];
          stream_ops[key] = (...args) => {
            FS.forceLoadFile(node);
            return fn(...args);
          };
        });
        function writeChunks(stream, buffer, offset, length, position) {
          var contents = stream.node.contents;
          if (position >= contents.length)
            return 0;
          var size = Math.min(contents.length - position, length);
          assert(size >= 0);
          if (contents.slice) { // normal array
            for (var i = 0; i < size; i++) {
              buffer[offset + i] = contents[position + i];
            }
          } else {
            for (var i = 0; i < size; i++) { // LazyUint8Array from sync binary XHR
              buffer[offset + i] = contents.get(position + i);
            }
          }
          return size;
        }
        // use a custom read function
        stream_ops.read = (stream, buffer, offset, length, position) => {
          FS.forceLoadFile(node);
          return writeChunks(stream, buffer, offset, length, position)
        };
        // use a custom mmap function
        stream_ops.mmap = (stream, length, position, prot, flags) => {
          FS.forceLoadFile(node);
          var ptr = mmapAlloc(length);
          if (!ptr) {
            throw new FS.ErrnoError(48);
          }
          writeChunks(stream, HEAP8, ptr, length, position);
          return { ptr, allocated: true };
        };
        node.stream_ops = stream_ops;
        return node;
      },
  absolutePath() {
        abort('FS.absolutePath has been removed; use PATH_FS.resolve instead');
      },
  createFolder() {
        abort('FS.createFolder has been removed; use FS.mkdir instead');
      },
  createLink() {
        abort('FS.createLink has been removed; use FS.symlink instead');
      },
  joinPath() {
        abort('FS.joinPath has been removed; use PATH.join instead');
      },
  mmapAlloc() {
        abort('FS.mmapAlloc has been replaced by the top level function mmapAlloc');
      },
  standardizePath() {
        abort('FS.standardizePath has been removed; use PATH.normalize instead');
      },
  };
  
  var SYSCALLS = {
  DEFAULT_POLLMASK:5,
  calculateAt(dirfd, path, allowEmpty) {
        if (PATH.isAbs(path)) {
          return path;
        }
        // relative path
        var dir;
        if (dirfd === -100) {
          dir = FS.cwd();
        } else {
          var dirstream = SYSCALLS.getStreamFromFD(dirfd);
          dir = dirstream.path;
        }
        if (path.length == 0) {
          if (!allowEmpty) {
            throw new FS.ErrnoError(44);;
          }
          return dir;
        }
        return dir + '/' + path;
      },
  doStat(func, path, buf) {
        var stat = func(path);
        HEAP32[((buf)>>2)] = stat.dev;
        HEAP32[(((buf)+(4))>>2)] = stat.mode;
        HEAPU32[(((buf)+(8))>>2)] = stat.nlink;
        HEAP32[(((buf)+(12))>>2)] = stat.uid;
        HEAP32[(((buf)+(16))>>2)] = stat.gid;
        HEAP32[(((buf)+(20))>>2)] = stat.rdev;
        (tempI64 = [stat.size>>>0,(tempDouble = stat.size,(+(Math.abs(tempDouble))) >= 1.0 ? (tempDouble > 0.0 ? (+(Math.floor((tempDouble)/4294967296.0)))>>>0 : (~~((+(Math.ceil((tempDouble - +(((~~(tempDouble)))>>>0))/4294967296.0)))))>>>0) : 0)], HEAP32[(((buf)+(24))>>2)] = tempI64[0],HEAP32[(((buf)+(28))>>2)] = tempI64[1]);
        HEAP32[(((buf)+(32))>>2)] = 4096;
        HEAP32[(((buf)+(36))>>2)] = stat.blocks;
        var atime = stat.atime.getTime();
        var mtime = stat.mtime.getTime();
        var ctime = stat.ctime.getTime();
        (tempI64 = [Math.floor(atime / 1000)>>>0,(tempDouble = Math.floor(atime / 1000),(+(Math.abs(tempDouble))) >= 1.0 ? (tempDouble > 0.0 ? (+(Math.floor((tempDouble)/4294967296.0)))>>>0 : (~~((+(Math.ceil((tempDouble - +(((~~(tempDouble)))>>>0))/4294967296.0)))))>>>0) : 0)], HEAP32[(((buf)+(40))>>2)] = tempI64[0],HEAP32[(((buf)+(44))>>2)] = tempI64[1]);
        HEAPU32[(((buf)+(48))>>2)] = (atime % 1000) * 1000 * 1000;
        (tempI64 = [Math.floor(mtime / 1000)>>>0,(tempDouble = Math.floor(mtime / 1000),(+(Math.abs(tempDouble))) >= 1.0 ? (tempDouble > 0.0 ? (+(Math.floor((tempDouble)/4294967296.0)))>>>0 : (~~((+(Math.ceil((tempDouble - +(((~~(tempDouble)))>>>0))/4294967296.0)))))>>>0) : 0)], HEAP32[(((buf)+(56))>>2)] = tempI64[0],HEAP32[(((buf)+(60))>>2)] = tempI64[1]);
        HEAPU32[(((buf)+(64))>>2)] = (mtime % 1000) * 1000 * 1000;
        (tempI64 = [Math.floor(ctime / 1000)>>>0,(tempDouble = Math.floor(ctime / 1000),(+(Math.abs(tempDouble))) >= 1.0 ? (tempDouble > 0.0 ? (+(Math.floor((tempDouble)/4294967296.0)))>>>0 : (~~((+(Math.ceil((tempDouble - +(((~~(tempDouble)))>>>0))/4294967296.0)))))>>>0) : 0)], HEAP32[(((buf)+(72))>>2)] = tempI64[0],HEAP32[(((buf)+(76))>>2)] = tempI64[1]);
        HEAPU32[(((buf)+(80))>>2)] = (ctime % 1000) * 1000 * 1000;
        (tempI64 = [stat.ino>>>0,(tempDouble = stat.ino,(+(Math.abs(tempDouble))) >= 1.0 ? (tempDouble > 0.0 ? (+(Math.floor((tempDouble)/4294967296.0)))>>>0 : (~~((+(Math.ceil((tempDouble - +(((~~(tempDouble)))>>>0))/4294967296.0)))))>>>0) : 0)], HEAP32[(((buf)+(88))>>2)] = tempI64[0],HEAP32[(((buf)+(92))>>2)] = tempI64[1]);
        return 0;
      },
  doMsync(addr, stream, len, flags, offset) {
        if (!FS.isFile(stream.node.mode)) {
          throw new FS.ErrnoError(43);
        }
        if (flags & 2) {
          // MAP_PRIVATE calls need not to be synced back to underlying fs
          return 0;
        }
        var buffer = HEAPU8.slice(addr, addr + len);
        FS.msync(stream, buffer, offset, len, flags);
      },
  getStreamFromFD(fd) {
        var stream = FS.getStreamChecked(fd);
        return stream;
      },
  varargs:undefined,
  getStr(ptr) {
        var ret = UTF8ToString(ptr);
        return ret;
      },
  };
  function ___syscall_faccessat(dirfd, path, amode, flags) {
  try {
  
      path = SYSCALLS.getStr(path);
      assert(flags === 0 || flags == 512);
      path = SYSCALLS.calculateAt(dirfd, path);
      if (amode & ~7) {
        // need a valid mode
        return -28;
      }
      var lookup = FS.lookupPath(path, { follow: true });
      var node = lookup.node;
      if (!node) {
        return -44;
      }
      var perms = '';
      if (amode & 4) perms += 'r';
      if (amode & 2) perms += 'w';
      if (amode & 1) perms += 'x';
      if (perms /* otherwise, they've just passed F_OK */ && FS.nodePermissions(node, perms)) {
        return -2;
      }
      return 0;
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  }

  /** @suppress {duplicate } */
  var syscallGetVarargI = () => {
      assert(SYSCALLS.varargs != undefined);
      // the `+` prepended here is necessary to convince the JSCompiler that varargs is indeed a number.
      var ret = HEAP32[((+SYSCALLS.varargs)>>2)];
      SYSCALLS.varargs += 4;
      return ret;
    };
  var syscallGetVarargP = syscallGetVarargI;
  
  
  function ___syscall_fcntl64(fd, cmd, varargs) {
  SYSCALLS.varargs = varargs;
  try {
  
      var stream = SYSCALLS.getStreamFromFD(fd);
      switch (cmd) {
        case 0: {
          var arg = syscallGetVarargI();
          if (arg < 0) {
            return -28;
          }
          while (FS.streams[arg]) {
            arg++;
          }
          var newStream;
          newStream = FS.dupStream(stream, arg);
          return newStream.fd;
        }
        case 1:
        case 2:
          return 0;  // FD_CLOEXEC makes no sense for a single process.
        case 3:
          return stream.flags;
        case 4: {
          var arg = syscallGetVarargI();
          stream.flags |= arg;
          return 0;
        }
        case 12: {
          var arg = syscallGetVarargP();
          var offset = 0;
          // We're always unlocked.
          HEAP16[(((arg)+(offset))>>1)] = 2;
          return 0;
        }
        case 13:
        case 14:
          return 0; // Pretend that the locking is successful.
      }
      return -28;
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  }

  function ___syscall_fstat64(fd, buf) {
  try {
  
      var stream = SYSCALLS.getStreamFromFD(fd);
      return SYSCALLS.doStat(FS.stat, stream.path, buf);
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  }

  
  var stringToUTF8 = (str, outPtr, maxBytesToWrite) => {
      assert(typeof maxBytesToWrite == 'number', 'stringToUTF8(str, outPtr, maxBytesToWrite) is missing the third parameter that specifies the length of the output buffer!');
      return stringToUTF8Array(str, HEAPU8, outPtr, maxBytesToWrite);
    };
  function ___syscall_getcwd(buf, size) {
  try {
  
      if (size === 0) return -28;
      var cwd = FS.cwd();
      var cwdLengthInBytes = lengthBytesUTF8(cwd) + 1;
      if (size < cwdLengthInBytes) return -68;
      stringToUTF8(cwd, buf, size);
      return cwdLengthInBytes;
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  }

  
  function ___syscall_getdents64(fd, dirp, count) {
  try {
  
      var stream = SYSCALLS.getStreamFromFD(fd)
      stream.getdents ||= FS.readdir(stream.path);
  
      var struct_size = 280;
      var pos = 0;
      var off = FS.llseek(stream, 0, 1);
  
      var startIdx = Math.floor(off / struct_size);
      var endIdx = Math.min(stream.getdents.length, startIdx + Math.floor(count/struct_size))
      for (var idx = startIdx; idx < endIdx; idx++) {
        var id;
        var type;
        var name = stream.getdents[idx];
        if (name === '.') {
          id = stream.node.id;
          type = 4; // DT_DIR
        }
        else if (name === '..') {
          var lookup = FS.lookupPath(stream.path, { parent: true });
          id = lookup.node.id;
          type = 4; // DT_DIR
        }
        else {
          var child;
          try {
            child = FS.lookupNode(stream.node, name);
          } catch (e) {
            // If the entry is not a directory, file, or symlink, nodefs
            // lookupNode will raise EINVAL. Skip these and continue.
            if (e?.errno === 28) {
              continue;
            }
            throw e;
          }
          id = child.id;
          type = FS.isChrdev(child.mode) ? 2 :  // DT_CHR, character device.
                 FS.isDir(child.mode) ? 4 :     // DT_DIR, directory.
                 FS.isLink(child.mode) ? 10 :   // DT_LNK, symbolic link.
                 8;                             // DT_REG, regular file.
        }
        assert(id);
        (tempI64 = [id>>>0,(tempDouble = id,(+(Math.abs(tempDouble))) >= 1.0 ? (tempDouble > 0.0 ? (+(Math.floor((tempDouble)/4294967296.0)))>>>0 : (~~((+(Math.ceil((tempDouble - +(((~~(tempDouble)))>>>0))/4294967296.0)))))>>>0) : 0)], HEAP32[((dirp + pos)>>2)] = tempI64[0],HEAP32[(((dirp + pos)+(4))>>2)] = tempI64[1]);
        (tempI64 = [(idx + 1) * struct_size>>>0,(tempDouble = (idx + 1) * struct_size,(+(Math.abs(tempDouble))) >= 1.0 ? (tempDouble > 0.0 ? (+(Math.floor((tempDouble)/4294967296.0)))>>>0 : (~~((+(Math.ceil((tempDouble - +(((~~(tempDouble)))>>>0))/4294967296.0)))))>>>0) : 0)], HEAP32[(((dirp + pos)+(8))>>2)] = tempI64[0],HEAP32[(((dirp + pos)+(12))>>2)] = tempI64[1]);
        HEAP16[(((dirp + pos)+(16))>>1)] = 280;
        HEAP8[(dirp + pos)+(18)] = type;
        stringToUTF8(name, dirp + pos + 19, 256);
        pos += struct_size;
      }
      FS.llseek(stream, idx * struct_size, 0);
      return pos;
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  }

  
  function ___syscall_ioctl(fd, op, varargs) {
  SYSCALLS.varargs = varargs;
  try {
  
      var stream = SYSCALLS.getStreamFromFD(fd);
      switch (op) {
        case 21509: {
          if (!stream.tty) return -59;
          return 0;
        }
        case 21505: {
          if (!stream.tty) return -59;
          if (stream.tty.ops.ioctl_tcgets) {
            var termios = stream.tty.ops.ioctl_tcgets(stream);
            var argp = syscallGetVarargP();
            HEAP32[((argp)>>2)] = termios.c_iflag || 0;
            HEAP32[(((argp)+(4))>>2)] = termios.c_oflag || 0;
            HEAP32[(((argp)+(8))>>2)] = termios.c_cflag || 0;
            HEAP32[(((argp)+(12))>>2)] = termios.c_lflag || 0;
            for (var i = 0; i < 32; i++) {
              HEAP8[(argp + i)+(17)] = termios.c_cc[i] || 0;
            }
            return 0;
          }
          return 0;
        }
        case 21510:
        case 21511:
        case 21512: {
          if (!stream.tty) return -59;
          return 0; // no-op, not actually adjusting terminal settings
        }
        case 21506:
        case 21507:
        case 21508: {
          if (!stream.tty) return -59;
          if (stream.tty.ops.ioctl_tcsets) {
            var argp = syscallGetVarargP();
            var c_iflag = HEAP32[((argp)>>2)];
            var c_oflag = HEAP32[(((argp)+(4))>>2)];
            var c_cflag = HEAP32[(((argp)+(8))>>2)];
            var c_lflag = HEAP32[(((argp)+(12))>>2)];
            var c_cc = []
            for (var i = 0; i < 32; i++) {
              c_cc.push(HEAP8[(argp + i)+(17)]);
            }
            return stream.tty.ops.ioctl_tcsets(stream.tty, op, { c_iflag, c_oflag, c_cflag, c_lflag, c_cc });
          }
          return 0; // no-op, not actually adjusting terminal settings
        }
        case 21519: {
          if (!stream.tty) return -59;
          var argp = syscallGetVarargP();
          HEAP32[((argp)>>2)] = 0;
          return 0;
        }
        case 21520: {
          if (!stream.tty) return -59;
          return -28; // not supported
        }
        case 21531: {
          var argp = syscallGetVarargP();
          return FS.ioctl(stream, op, argp);
        }
        case 21523: {
          // TODO: in theory we should write to the winsize struct that gets
          // passed in, but for now musl doesn't read anything on it
          if (!stream.tty) return -59;
          if (stream.tty.ops.ioctl_tiocgwinsz) {
            var winsize = stream.tty.ops.ioctl_tiocgwinsz(stream.tty);
            var argp = syscallGetVarargP();
            HEAP16[((argp)>>1)] = winsize[0];
            HEAP16[(((argp)+(2))>>1)] = winsize[1];
          }
          return 0;
        }
        case 21524: {
          // TODO: technically, this ioctl call should change the window size.
          // but, since emscripten doesn't have any concept of a terminal window
          // yet, we'll just silently throw it away as we do TIOCGWINSZ
          if (!stream.tty) return -59;
          return 0;
        }
        case 21515: {
          if (!stream.tty) return -59;
          return 0;
        }
        default: return -28; // not supported
      }
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  }

  function ___syscall_lstat64(path, buf) {
  try {
  
      path = SYSCALLS.getStr(path);
      return SYSCALLS.doStat(FS.lstat, path, buf);
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  }

  function ___syscall_newfstatat(dirfd, path, buf, flags) {
  try {
  
      path = SYSCALLS.getStr(path);
      var nofollow = flags & 256;
      var allowEmpty = flags & 4096;
      flags = flags & (~6400);
      assert(!flags, `unknown flags in __syscall_newfstatat: ${flags}`);
      path = SYSCALLS.calculateAt(dirfd, path, allowEmpty);
      return SYSCALLS.doStat(nofollow ? FS.lstat : FS.stat, path, buf);
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  }

  
  function ___syscall_openat(dirfd, path, flags, varargs) {
  SYSCALLS.varargs = varargs;
  try {
  
      path = SYSCALLS.getStr(path);
      path = SYSCALLS.calculateAt(dirfd, path);
      var mode = varargs ? syscallGetVarargI() : 0;
      return FS.open(path, flags, mode).fd;
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  }

  
  
  function ___syscall_readlinkat(dirfd, path, buf, bufsize) {
  try {
  
      path = SYSCALLS.getStr(path);
      path = SYSCALLS.calculateAt(dirfd, path);
      if (bufsize <= 0) return -28;
      var ret = FS.readlink(path);
  
      var len = Math.min(bufsize, lengthBytesUTF8(ret));
      var endChar = HEAP8[buf+len];
      stringToUTF8(ret, buf, bufsize+1);
      // readlink is one of the rare functions that write out a C string, but does never append a null to the output buffer(!)
      // stringToUTF8() always appends a null byte, so restore the character under the null byte after the write.
      HEAP8[buf+len] = endChar;
      return len;
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  }

  function ___syscall_stat64(path, buf) {
  try {
  
      path = SYSCALLS.getStr(path);
      return SYSCALLS.doStat(FS.stat, path, buf);
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  }

  function ___syscall_unlinkat(dirfd, path, flags) {
  try {
  
      path = SYSCALLS.getStr(path);
      path = SYSCALLS.calculateAt(dirfd, path);
      if (flags === 0) {
        FS.unlink(path);
      } else if (flags === 512) {
        FS.rmdir(path);
      } else {
        abort('Invalid flags passed to unlinkat');
      }
      return 0;
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  }

  var __abort_js = () =>
      abort('native code called abort()');

  var __emscripten_memcpy_js = (dest, src, num) => HEAPU8.copyWithin(dest, src, src + num);

  var runtimeKeepaliveCounter = 0;
  var __emscripten_runtime_keepalive_clear = () => {
      noExitRuntime = false;
      runtimeKeepaliveCounter = 0;
    };

  var convertI32PairToI53Checked = (lo, hi) => {
      assert(lo == (lo >>> 0) || lo == (lo|0)); // lo should either be a i32 or a u32
      assert(hi === (hi|0));                    // hi should be a i32
      return ((hi + 0x200000) >>> 0 < 0x400001 - !!lo) ? (lo >>> 0) + hi * 4294967296 : NaN;
    };
  function __gmtime_js(time_low, time_high,tmPtr) {
    var time = convertI32PairToI53Checked(time_low, time_high);
  
    
      var date = new Date(time * 1000);
      HEAP32[((tmPtr)>>2)] = date.getUTCSeconds();
      HEAP32[(((tmPtr)+(4))>>2)] = date.getUTCMinutes();
      HEAP32[(((tmPtr)+(8))>>2)] = date.getUTCHours();
      HEAP32[(((tmPtr)+(12))>>2)] = date.getUTCDate();
      HEAP32[(((tmPtr)+(16))>>2)] = date.getUTCMonth();
      HEAP32[(((tmPtr)+(20))>>2)] = date.getUTCFullYear()-1900;
      HEAP32[(((tmPtr)+(24))>>2)] = date.getUTCDay();
      var start = Date.UTC(date.getUTCFullYear(), 0, 1, 0, 0, 0, 0);
      var yday = ((date.getTime() - start) / (1000 * 60 * 60 * 24))|0;
      HEAP32[(((tmPtr)+(28))>>2)] = yday;
    ;
  }

  var isLeapYear = (year) => year%4 === 0 && (year%100 !== 0 || year%400 === 0);
  
  var MONTH_DAYS_LEAP_CUMULATIVE = [0,31,60,91,121,152,182,213,244,274,305,335];
  
  var MONTH_DAYS_REGULAR_CUMULATIVE = [0,31,59,90,120,151,181,212,243,273,304,334];
  var ydayFromDate = (date) => {
      var leap = isLeapYear(date.getFullYear());
      var monthDaysCumulative = (leap ? MONTH_DAYS_LEAP_CUMULATIVE : MONTH_DAYS_REGULAR_CUMULATIVE);
      var yday = monthDaysCumulative[date.getMonth()] + date.getDate() - 1; // -1 since it's days since Jan 1
  
      return yday;
    };
  
  function __localtime_js(time_low, time_high,tmPtr) {
    var time = convertI32PairToI53Checked(time_low, time_high);
  
    
      var date = new Date(time*1000);
      HEAP32[((tmPtr)>>2)] = date.getSeconds();
      HEAP32[(((tmPtr)+(4))>>2)] = date.getMinutes();
      HEAP32[(((tmPtr)+(8))>>2)] = date.getHours();
      HEAP32[(((tmPtr)+(12))>>2)] = date.getDate();
      HEAP32[(((tmPtr)+(16))>>2)] = date.getMonth();
      HEAP32[(((tmPtr)+(20))>>2)] = date.getFullYear()-1900;
      HEAP32[(((tmPtr)+(24))>>2)] = date.getDay();
  
      var yday = ydayFromDate(date)|0;
      HEAP32[(((tmPtr)+(28))>>2)] = yday;
      HEAP32[(((tmPtr)+(36))>>2)] = -(date.getTimezoneOffset() * 60);
  
      // Attention: DST is in December in South, and some regions don't have DST at all.
      var start = new Date(date.getFullYear(), 0, 1);
      var summerOffset = new Date(date.getFullYear(), 6, 1).getTimezoneOffset();
      var winterOffset = start.getTimezoneOffset();
      var dst = (summerOffset != winterOffset && date.getTimezoneOffset() == Math.min(winterOffset, summerOffset))|0;
      HEAP32[(((tmPtr)+(32))>>2)] = dst;
    ;
  }

  
  
  
  
  
  function __mmap_js(len,prot,flags,fd,offset_low, offset_high,allocated,addr) {
    var offset = convertI32PairToI53Checked(offset_low, offset_high);
  
    
  try {
  
      if (isNaN(offset)) return 61;
      var stream = SYSCALLS.getStreamFromFD(fd);
      var res = FS.mmap(stream, len, offset, prot, flags);
      var ptr = res.ptr;
      HEAP32[((allocated)>>2)] = res.allocated;
      HEAPU32[((addr)>>2)] = ptr;
      return 0;
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  ;
  }

  
  function __munmap_js(addr,len,prot,flags,fd,offset_low, offset_high) {
    var offset = convertI32PairToI53Checked(offset_low, offset_high);
  
    
  try {
  
      var stream = SYSCALLS.getStreamFromFD(fd);
      if (prot & 2) {
        SYSCALLS.doMsync(addr, stream, len, flags, offset);
      }
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return -e.errno;
  }
  ;
  }

  
  var __tzset_js = (timezone, daylight, std_name, dst_name) => {
      // TODO: Use (malleable) environment variables instead of system settings.
      var currentYear = new Date().getFullYear();
      var winter = new Date(currentYear, 0, 1);
      var summer = new Date(currentYear, 6, 1);
      var winterOffset = winter.getTimezoneOffset();
      var summerOffset = summer.getTimezoneOffset();
  
      // Local standard timezone offset. Local standard time is not adjusted for
      // daylight savings.  This code uses the fact that getTimezoneOffset returns
      // a greater value during Standard Time versus Daylight Saving Time (DST).
      // Thus it determines the expected output during Standard Time, and it
      // compares whether the output of the given date the same (Standard) or less
      // (DST).
      var stdTimezoneOffset = Math.max(winterOffset, summerOffset);
  
      // timezone is specified as seconds west of UTC ("The external variable
      // `timezone` shall be set to the difference, in seconds, between
      // Coordinated Universal Time (UTC) and local standard time."), the same
      // as returned by stdTimezoneOffset.
      // See http://pubs.opengroup.org/onlinepubs/009695399/functions/tzset.html
      HEAPU32[((timezone)>>2)] = stdTimezoneOffset * 60;
  
      HEAP32[((daylight)>>2)] = Number(winterOffset != summerOffset);
  
      var extractZone = (timezoneOffset) => {
        // Why inverse sign?
        // Read here https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Date/getTimezoneOffset
        var sign = timezoneOffset >= 0 ? "-" : "+";
  
        var absOffset = Math.abs(timezoneOffset)
        var hours = String(Math.floor(absOffset / 60)).padStart(2, "0");
        var minutes = String(absOffset % 60).padStart(2, "0");
  
        return `UTC${sign}${hours}${minutes}`;
      }
  
      var winterName = extractZone(winterOffset);
      var summerName = extractZone(summerOffset);
      assert(winterName);
      assert(summerName);
      assert(lengthBytesUTF8(winterName) <= 16, `timezone name truncated to fit in TZNAME_MAX (${winterName})`);
      assert(lengthBytesUTF8(summerName) <= 16, `timezone name truncated to fit in TZNAME_MAX (${summerName})`);
      if (summerOffset < winterOffset) {
        // Northern hemisphere
        stringToUTF8(winterName, std_name, 17);
        stringToUTF8(summerName, dst_name, 17);
      } else {
        stringToUTF8(winterName, dst_name, 17);
        stringToUTF8(summerName, std_name, 17);
      }
    };

  var _emscripten_date_now = () => Date.now();

  var _emscripten_err = (str) => err(UTF8ToString(str));

  var getHeapMax = () =>
      // Stay one Wasm page short of 4GB: while e.g. Chrome is able to allocate
      // full 4GB Wasm memories, the size will wrap back to 0 bytes in Wasm side
      // for any code that deals with heap sizes, which would require special
      // casing all heap size related code to treat 0 specially.
      2147483648;
  var _emscripten_get_heap_max = () => getHeapMax();

  
  
  var growMemory = (size) => {
      var b = wasmMemory.buffer;
      var pages = ((size - b.byteLength + 65535) / 65536) | 0;
      try {
        // round size grow request up to wasm page size (fixed 64KB per spec)
        wasmMemory.grow(pages); // .grow() takes a delta compared to the previous size
        updateMemoryViews();
        return 1 /*success*/;
      } catch(e) {
        err(`growMemory: Attempted to grow heap from ${b.byteLength} bytes to ${size} bytes, but got error: ${e}`);
      }
      // implicit 0 return to save code size (caller will cast "undefined" into 0
      // anyhow)
    };
  var _emscripten_resize_heap = (requestedSize) => {
      var oldSize = HEAPU8.length;
      // With CAN_ADDRESS_2GB or MEMORY64, pointers are already unsigned.
      requestedSize >>>= 0;
      // With multithreaded builds, races can happen (another thread might increase the size
      // in between), so return a failure, and let the caller retry.
      assert(requestedSize > oldSize);
  
      // Memory resize rules:
      // 1.  Always increase heap size to at least the requested size, rounded up
      //     to next page multiple.
      // 2a. If MEMORY_GROWTH_LINEAR_STEP == -1, excessively resize the heap
      //     geometrically: increase the heap size according to
      //     MEMORY_GROWTH_GEOMETRIC_STEP factor (default +20%), At most
      //     overreserve by MEMORY_GROWTH_GEOMETRIC_CAP bytes (default 96MB).
      // 2b. If MEMORY_GROWTH_LINEAR_STEP != -1, excessively resize the heap
      //     linearly: increase the heap size by at least
      //     MEMORY_GROWTH_LINEAR_STEP bytes.
      // 3.  Max size for the heap is capped at 2048MB-WASM_PAGE_SIZE, or by
      //     MAXIMUM_MEMORY, or by ASAN limit, depending on which is smallest
      // 4.  If we were unable to allocate as much memory, it may be due to
      //     over-eager decision to excessively reserve due to (3) above.
      //     Hence if an allocation fails, cut down on the amount of excess
      //     growth, in an attempt to succeed to perform a smaller allocation.
  
      // A limit is set for how much we can grow. We should not exceed that
      // (the wasm binary specifies it, so if we tried, we'd fail anyhow).
      var maxHeapSize = getHeapMax();
      if (requestedSize > maxHeapSize) {
        err(`Cannot enlarge memory, requested ${requestedSize} bytes, but the limit is ${maxHeapSize} bytes!`);
        return false;
      }
  
      // Loop through potential heap size increases. If we attempt a too eager
      // reservation that fails, cut down on the attempted size and reserve a
      // smaller bump instead. (max 3 times, chosen somewhat arbitrarily)
      for (var cutDown = 1; cutDown <= 4; cutDown *= 2) {
        var overGrownHeapSize = oldSize * (1 + 0.2 / cutDown); // ensure geometric growth
        // but limit overreserving (default to capping at +96MB overgrowth at most)
        overGrownHeapSize = Math.min(overGrownHeapSize, requestedSize + 100663296 );
  
        var newSize = Math.min(maxHeapSize, alignMemory(Math.max(requestedSize, overGrownHeapSize), 65536));
  
        var replacement = growMemory(newSize);
        if (replacement) {
  
          return true;
        }
      }
      err(`Failed to grow the heap from ${oldSize} bytes to ${newSize} bytes, not enough memory!`);
      return false;
    };

  var ENV = {
  };
  
  var getExecutableName = () => thisProgram || './this.program';
  var getEnvStrings = () => {
      if (!getEnvStrings.strings) {
        // Default values.
        // Browser language detection #8751
        var lang = ((typeof navigator == 'object' && navigator.languages && navigator.languages[0]) || 'C').replace('-', '_') + '.UTF-8';
        var env = {
          'USER': 'web_user',
          'LOGNAME': 'web_user',
          'PATH': '/',
          'PWD': '/',
          'HOME': '/home/web_user',
          'LANG': lang,
          '_': getExecutableName()
        };
        // Apply the user-provided values, if any.
        for (var x in ENV) {
          // x is a key in ENV; if ENV[x] is undefined, that means it was
          // explicitly set to be so. We allow user code to do that to
          // force variables with default values to remain unset.
          if (ENV[x] === undefined) delete env[x];
          else env[x] = ENV[x];
        }
        var strings = [];
        for (var x in env) {
          strings.push(`${x}=${env[x]}`);
        }
        getEnvStrings.strings = strings;
      }
      return getEnvStrings.strings;
    };
  
  var stringToAscii = (str, buffer) => {
      for (var i = 0; i < str.length; ++i) {
        assert(str.charCodeAt(i) === (str.charCodeAt(i) & 0xff));
        HEAP8[buffer++] = str.charCodeAt(i);
      }
      // Null-terminate the string
      HEAP8[buffer] = 0;
    };
  var _environ_get = (__environ, environ_buf) => {
      var bufSize = 0;
      getEnvStrings().forEach((string, i) => {
        var ptr = environ_buf + bufSize;
        HEAPU32[(((__environ)+(i*4))>>2)] = ptr;
        stringToAscii(string, ptr);
        bufSize += string.length + 1;
      });
      return 0;
    };

  var _environ_sizes_get = (penviron_count, penviron_buf_size) => {
      var strings = getEnvStrings();
      HEAPU32[((penviron_count)>>2)] = strings.length;
      var bufSize = 0;
      strings.forEach((string) => bufSize += string.length + 1);
      HEAPU32[((penviron_buf_size)>>2)] = bufSize;
      return 0;
    };

  
  var keepRuntimeAlive = () => noExitRuntime || runtimeKeepaliveCounter > 0;
  var _proc_exit = (code) => {
      EXITSTATUS = code;
      if (!keepRuntimeAlive()) {
        Module['onExit']?.(code);
        ABORT = true;
      }
      quit_(code, new ExitStatus(code));
    };
  
  
  /** @suppress {duplicate } */
  /** @param {boolean|number=} implicit */
  var exitJS = (status, implicit) => {
      EXITSTATUS = status;
  
      if (!keepRuntimeAlive()) {
        exitRuntime();
      }
  
      // if exit() was called explicitly, warn the user if the runtime isn't actually being shut down
      if (keepRuntimeAlive() && !implicit) {
        var msg = `program exited (with status: ${status}), but keepRuntimeAlive() is set (counter=${runtimeKeepaliveCounter}) due to an async operation, so halting execution but not exiting the runtime or preventing further async execution (you can use emscripten_force_exit, if you want to force a true shutdown)`;
        readyPromiseReject(msg);
        err(msg);
      }
  
      _proc_exit(status);
    };
  var _exit = exitJS;

  function _fd_close(fd) {
  try {
  
      var stream = SYSCALLS.getStreamFromFD(fd);
      FS.close(stream);
      return 0;
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return e.errno;
  }
  }

  function _fd_fdstat_get(fd, pbuf) {
  try {
  
      var rightsBase = 0;
      var rightsInheriting = 0;
      var flags = 0;
      {
        var stream = SYSCALLS.getStreamFromFD(fd);
        // All character devices are terminals (other things a Linux system would
        // assume is a character device, like the mouse, we have special APIs for).
        var type = stream.tty ? 2 :
                   FS.isDir(stream.mode) ? 3 :
                   FS.isLink(stream.mode) ? 7 :
                   4;
      }
      HEAP8[pbuf] = type;
      HEAP16[(((pbuf)+(2))>>1)] = flags;
      (tempI64 = [rightsBase>>>0,(tempDouble = rightsBase,(+(Math.abs(tempDouble))) >= 1.0 ? (tempDouble > 0.0 ? (+(Math.floor((tempDouble)/4294967296.0)))>>>0 : (~~((+(Math.ceil((tempDouble - +(((~~(tempDouble)))>>>0))/4294967296.0)))))>>>0) : 0)], HEAP32[(((pbuf)+(8))>>2)] = tempI64[0],HEAP32[(((pbuf)+(12))>>2)] = tempI64[1]);
      (tempI64 = [rightsInheriting>>>0,(tempDouble = rightsInheriting,(+(Math.abs(tempDouble))) >= 1.0 ? (tempDouble > 0.0 ? (+(Math.floor((tempDouble)/4294967296.0)))>>>0 : (~~((+(Math.ceil((tempDouble - +(((~~(tempDouble)))>>>0))/4294967296.0)))))>>>0) : 0)], HEAP32[(((pbuf)+(16))>>2)] = tempI64[0],HEAP32[(((pbuf)+(20))>>2)] = tempI64[1]);
      return 0;
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return e.errno;
  }
  }

  /** @param {number=} offset */
  var doReadv = (stream, iov, iovcnt, offset) => {
      var ret = 0;
      for (var i = 0; i < iovcnt; i++) {
        var ptr = HEAPU32[((iov)>>2)];
        var len = HEAPU32[(((iov)+(4))>>2)];
        iov += 8;
        var curr = FS.read(stream, HEAP8, ptr, len, offset);
        if (curr < 0) return -1;
        ret += curr;
        if (curr < len) break; // nothing more to read
        if (typeof offset != 'undefined') {
          offset += curr;
        }
      }
      return ret;
    };
  
  function _fd_read(fd, iov, iovcnt, pnum) {
  try {
  
      var stream = SYSCALLS.getStreamFromFD(fd);
      var num = doReadv(stream, iov, iovcnt);
      HEAPU32[((pnum)>>2)] = num;
      return 0;
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return e.errno;
  }
  }

  
  function _fd_seek(fd,offset_low, offset_high,whence,newOffset) {
    var offset = convertI32PairToI53Checked(offset_low, offset_high);
  
    
  try {
  
      if (isNaN(offset)) return 61;
      var stream = SYSCALLS.getStreamFromFD(fd);
      FS.llseek(stream, offset, whence);
      (tempI64 = [stream.position>>>0,(tempDouble = stream.position,(+(Math.abs(tempDouble))) >= 1.0 ? (tempDouble > 0.0 ? (+(Math.floor((tempDouble)/4294967296.0)))>>>0 : (~~((+(Math.ceil((tempDouble - +(((~~(tempDouble)))>>>0))/4294967296.0)))))>>>0) : 0)], HEAP32[((newOffset)>>2)] = tempI64[0],HEAP32[(((newOffset)+(4))>>2)] = tempI64[1]);
      if (stream.getdents && offset === 0 && whence === 0) stream.getdents = null; // reset readdir state
      return 0;
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return e.errno;
  }
  ;
  }

  /** @param {number=} offset */
  var doWritev = (stream, iov, iovcnt, offset) => {
      var ret = 0;
      for (var i = 0; i < iovcnt; i++) {
        var ptr = HEAPU32[((iov)>>2)];
        var len = HEAPU32[(((iov)+(4))>>2)];
        iov += 8;
        var curr = FS.write(stream, HEAP8, ptr, len, offset);
        if (curr < 0) return -1;
        ret += curr;
        if (curr < len) {
          // No more space to write.
          break;
        }
        if (typeof offset != 'undefined') {
          offset += curr;
        }
      }
      return ret;
    };
  
  function _fd_write(fd, iov, iovcnt, pnum) {
  try {
  
      var stream = SYSCALLS.getStreamFromFD(fd);
      var num = doWritev(stream, iov, iovcnt);
      HEAPU32[((pnum)>>2)] = num;
      return 0;
    } catch (e) {
    if (typeof FS == 'undefined' || !(e.name === 'ErrnoError')) throw e;
    return e.errno;
  }
  }



  var handleException = (e) => {
      // Certain exception types we do not treat as errors since they are used for
      // internal control flow.
      // 1. ExitStatus, which is thrown by exit()
      // 2. "unwind", which is thrown by emscripten_unwind_to_js_event_loop() and others
      //    that wish to return to JS event loop.
      if (e instanceof ExitStatus || e == 'unwind') {
        return EXITSTATUS;
      }
      checkStackCookie();
      if (e instanceof WebAssembly.RuntimeError) {
        if (_emscripten_stack_get_current() <= 0) {
          err('Stack overflow detected.  You can try increasing -sSTACK_SIZE (currently set to 16777216)');
        }
      }
      quit_(1, e);
    };

  
  
  var stackAlloc = (sz) => __emscripten_stack_alloc(sz);
  var stringToUTF8OnStack = (str) => {
      var size = lengthBytesUTF8(str) + 1;
      var ret = stackAlloc(size);
      stringToUTF8(str, ret, size);
      return ret;
    };



  var FS_createPath = FS.createPath;



  var FS_unlink = (path) => FS.unlink(path);

  var FS_createLazyFile = FS.createLazyFile;

  var FS_createDevice = FS.createDevice;

  FS.createPreloadedFile = FS_createPreloadedFile;
  FS.staticInit();
  // Set module methods based on EXPORTED_RUNTIME_METHODS
  Module["FS_createPath"] = FS.createPath;
  Module["FS_createDataFile"] = FS.createDataFile;
  Module["FS_createPreloadedFile"] = FS.createPreloadedFile;
  Module["FS_unlink"] = FS.unlink;
  Module["FS_createLazyFile"] = FS.createLazyFile;
  Module["FS_createDevice"] = FS.createDevice;
  ;
function checkIncomingModuleAPI() {
  ignoredModuleProp('fetchSettings');
}
var wasmImports = {
  /** @export */
  _Unwind_Backtrace: __Unwind_Backtrace,
  /** @export */
  _Unwind_GetIPInfo: __Unwind_GetIPInfo,
  /** @export */
  __call_sighandler: ___call_sighandler,
  /** @export */
  __syscall_faccessat: ___syscall_faccessat,
  /** @export */
  __syscall_fcntl64: ___syscall_fcntl64,
  /** @export */
  __syscall_fstat64: ___syscall_fstat64,
  /** @export */
  __syscall_getcwd: ___syscall_getcwd,
  /** @export */
  __syscall_getdents64: ___syscall_getdents64,
  /** @export */
  __syscall_ioctl: ___syscall_ioctl,
  /** @export */
  __syscall_lstat64: ___syscall_lstat64,
  /** @export */
  __syscall_newfstatat: ___syscall_newfstatat,
  /** @export */
  __syscall_openat: ___syscall_openat,
  /** @export */
  __syscall_readlinkat: ___syscall_readlinkat,
  /** @export */
  __syscall_stat64: ___syscall_stat64,
  /** @export */
  __syscall_unlinkat: ___syscall_unlinkat,
  /** @export */
  _abort_js: __abort_js,
  /** @export */
  _emscripten_memcpy_js: __emscripten_memcpy_js,
  /** @export */
  _emscripten_runtime_keepalive_clear: __emscripten_runtime_keepalive_clear,
  /** @export */
  _gmtime_js: __gmtime_js,
  /** @export */
  _localtime_js: __localtime_js,
  /** @export */
  _mmap_js: __mmap_js,
  /** @export */
  _munmap_js: __munmap_js,
  /** @export */
  _tzset_js: __tzset_js,
  /** @export */
  emscripten_date_now: _emscripten_date_now,
  /** @export */
  emscripten_err: _emscripten_err,
  /** @export */
  emscripten_get_heap_max: _emscripten_get_heap_max,
  /** @export */
  emscripten_resize_heap: _emscripten_resize_heap,
  /** @export */
  environ_get: _environ_get,
  /** @export */
  environ_sizes_get: _environ_sizes_get,
  /** @export */
  exit: _exit,
  /** @export */
  fd_close: _fd_close,
  /** @export */
  fd_fdstat_get: _fd_fdstat_get,
  /** @export */
  fd_read: _fd_read,
  /** @export */
  fd_seek: _fd_seek,
  /** @export */
  fd_write: _fd_write,
  /** @export */
  proc_exit: _proc_exit
};
var wasmExports;
createWasm();
var ___wasm_call_ctors = createExportWrapper('__wasm_call_ctors', 0);
var __Z20verify_gimple_in_cfgP8functionbb = Module['__Z20verify_gimple_in_cfgP8functionbb'] = createExportWrapper('_Z20verify_gimple_in_cfgP8functionbb', 3);
var __Z20verify_gimple_in_seqP6gimpleb = Module['__Z20verify_gimple_in_seqP6gimpleb'] = createExportWrapper('_Z20verify_gimple_in_seqP6gimpleb', 2);
var __Z12debug_c_treeP9tree_node = Module['__Z12debug_c_treeP9tree_node'] = createExportWrapper('_Z12debug_c_treeP9tree_node', 1);
var __Z21debug_print_page_listi = Module['__Z21debug_print_page_listi'] = createExportWrapper('_Z21debug_print_page_listi', 1);
var __Z21debug_bitmap_elt_fileP8_IO_FILEPK14bitmap_element = Module['__Z21debug_bitmap_elt_fileP8_IO_FILEPK14bitmap_element'] = createExportWrapper('_Z21debug_bitmap_elt_fileP8_IO_FILEPK14bitmap_element', 2);
var __Z17debug_bitmap_fileP8_IO_FILEPK11bitmap_head = Module['__Z17debug_bitmap_fileP8_IO_FILEPK11bitmap_head'] = createExportWrapper('_Z17debug_bitmap_fileP8_IO_FILEPK11bitmap_head', 2);
var __Z12debug_bitmapPK11bitmap_head = Module['__Z12debug_bitmapPK11bitmap_head'] = createExportWrapper('_Z12debug_bitmapPK11bitmap_head', 1);
var __Z12bitmap_printP8_IO_FILEPK11bitmap_headPKcS5_ = Module['__Z12bitmap_printP8_IO_FILEPK11bitmap_headPKcS5_'] = createExportWrapper('_Z12bitmap_printP8_IO_FILEPK11bitmap_headPKcS5_', 4);
var __Z5debugRK11bitmap_head = Module['__Z5debugRK11bitmap_head'] = createExportWrapper('_Z5debugRK11bitmap_head', 1);
var __Z5debugPK11bitmap_head = Module['__Z5debugPK11bitmap_head'] = createExportWrapper('_Z5debugPK11bitmap_head', 1);
var __Z5debugRK11auto_bitmap = Module['__Z5debugRK11auto_bitmap'] = createExportWrapper('_Z5debugRK11auto_bitmap', 1);
var __Z5debugPK11auto_bitmap = Module['__Z5debugPK11auto_bitmap'] = createExportWrapper('_Z5debugPK11auto_bitmap', 1);
var __Z5debugR8edge_def = Module['__Z5debugR8edge_def'] = createExportWrapper('_Z5debugR8edge_def', 1);
var __Z5debugP8edge_def = Module['__Z5debugP8edge_def'] = createExportWrapper('_Z5debugP8edge_def', 1);
var __Z5debugR3vecIP8edge_def7va_heap6vl_ptrE = Module['__Z5debugR3vecIP8edge_def7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugR3vecIP8edge_def7va_heap6vl_ptrE', 1);
var __Z5debugP3vecIP8edge_def7va_heap6vl_ptrE = Module['__Z5debugP3vecIP8edge_def7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugP3vecIP8edge_def7va_heap6vl_ptrE', 1);
var __Z5debugR3vecIP8edge_def5va_gc8vl_embedE = Module['__Z5debugR3vecIP8edge_def5va_gc8vl_embedE'] = createExportWrapper('_Z5debugR3vecIP8edge_def5va_gc8vl_embedE', 1);
var __Z5debugP3vecIP8edge_def5va_gc8vl_embedE = Module['__Z5debugP3vecIP8edge_def5va_gc8vl_embedE'] = createExportWrapper('_Z5debugP3vecIP8edge_def5va_gc8vl_embedE', 1);
var __Z5debugR8hash_setIP8edge_defLb0E19default_hash_traitsIS1_EE = Module['__Z5debugR8hash_setIP8edge_defLb0E19default_hash_traitsIS1_EE'] = createExportWrapper('_Z5debugR8hash_setIP8edge_defLb0E19default_hash_traitsIS1_EE', 1);
var __Z5debugP8hash_setIP8edge_defLb0E19default_hash_traitsIS1_EE = Module['__Z5debugP8hash_setIP8edge_defLb0E19default_hash_traitsIS1_EE'] = createExportWrapper('_Z5debugP8hash_setIP8edge_defLb0E19default_hash_traitsIS1_EE', 1);
var __Z8debug_bbP15basic_block_def = Module['__Z8debug_bbP15basic_block_def'] = createExportWrapper('_Z8debug_bbP15basic_block_def', 1);
var __Z8debug_bbP15basic_block_def9dump_flag = Module['__Z8debug_bbP15basic_block_def9dump_flag'] = createExportWrapper('_Z8debug_bbP15basic_block_def9dump_flag', 2);
var __Z10debug_bb_ni = Module['__Z10debug_bb_ni'] = createExportWrapper('_Z10debug_bb_ni', 1);
var __Z10debug_bb_ni9dump_flag = Module['__Z10debug_bb_ni9dump_flag'] = createExportWrapper('_Z10debug_bb_ni9dump_flag', 2);
var __Z15print_edge_listP8_IO_FILEP9edge_list = Module['__Z15print_edge_listP8_IO_FILEP9edge_list'] = createExportWrapper('_Z15print_edge_listP8_IO_FILEP9edge_list', 2);
var __Z16verify_edge_listP8_IO_FILEP9edge_list = Module['__Z16verify_edge_listP8_IO_FILEP9edge_list'] = createExportWrapper('_Z16verify_edge_listP8_IO_FILEP9edge_list', 2);
var __Z16verify_flow_infov = Module['__Z16verify_flow_infov'] = createExportWrapper('_Z16verify_flow_infov', 0);
var __Z10debug_treeP9tree_node = Module['__Z10debug_treeP9tree_node'] = createExportWrapper('_Z10debug_treeP9tree_node', 1);
var __Z5debugR15basic_block_def = Module['__Z5debugR15basic_block_def'] = createExportWrapper('_Z5debugR15basic_block_def', 1);
var __Z5debugP15basic_block_def = Module['__Z5debugP15basic_block_def'] = createExportWrapper('_Z5debugP15basic_block_def', 1);
var __Z5debugR3vecIP15basic_block_def7va_heap6vl_ptrE = Module['__Z5debugR3vecIP15basic_block_def7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugR3vecIP15basic_block_def7va_heap6vl_ptrE', 1);
var __Z5debugP3vecIP15basic_block_def7va_heap6vl_ptrE = Module['__Z5debugP3vecIP15basic_block_def7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugP3vecIP15basic_block_def7va_heap6vl_ptrE', 1);
var __Z5debugR3vecIP15basic_block_def5va_gc8vl_embedE = Module['__Z5debugR3vecIP15basic_block_def5va_gc8vl_embedE'] = createExportWrapper('_Z5debugR3vecIP15basic_block_def5va_gc8vl_embedE', 1);
var __Z5debugP3vecIP15basic_block_def5va_gc8vl_embedE = Module['__Z5debugP3vecIP15basic_block_def5va_gc8vl_embedE'] = createExportWrapper('_Z5debugP3vecIP15basic_block_def5va_gc8vl_embedE', 1);
var __Z5debugR8hash_setIP15basic_block_defLb0E19default_hash_traitsIS1_EE = Module['__Z5debugR8hash_setIP15basic_block_defLb0E19default_hash_traitsIS1_EE'] = createExportWrapper('_Z5debugR8hash_setIP15basic_block_defLb0E19default_hash_traitsIS1_EE', 1);
var __Z5debugP8hash_setIP15basic_block_defLb0E19default_hash_traitsIS1_EE = Module['__Z5debugP8hash_setIP15basic_block_defLb0E19default_hash_traitsIS1_EE'] = createExportWrapper('_Z5debugP8hash_setIP15basic_block_defLb0E19default_hash_traitsIS1_EE', 1);
var __Z15debug_flow_infov = Module['__Z15debug_flow_infov'] = createExportWrapper('_Z15debug_flow_infov', 0);
var __Z21verify_loop_structurev = Module['__Z21verify_loop_structurev'] = createExportWrapper('_Z21verify_loop_structurev', 0);
var __Z17verify_dominators13cdi_direction = Module['__Z17verify_dominators13cdi_direction'] = createExportWrapper('_Z17verify_dominators13cdi_direction', 1);
var __Z17verify_insn_chainv = Module['__Z17verify_insn_chainv'] = createExportWrapper('_Z17verify_insn_chainv', 0);
var __Z9debug_rtxPK7rtx_def = Module['__Z9debug_rtxPK7rtx_def'] = createExportWrapper('_Z9debug_rtxPK7rtx_def', 1);
var __ZN12symbol_table5debugEv = Module['__ZN12symbol_table5debugEv'] = createExportWrapper('_ZN12symbol_table5debugEv', 1);
var __ZN11symtab_node5debugEv = Module['__ZN11symtab_node5debugEv'] = createExportWrapper('_ZN11symtab_node5debugEv', 1);
var __ZN11symtab_node11verify_baseEv = Module['__ZN11symtab_node11verify_baseEv'] = createExportWrapper('_ZN11symtab_node11verify_baseEv', 1);
var __ZN11symtab_node6verifyEv = Module['__ZN11symtab_node6verifyEv'] = createExportWrapper('_ZN11symtab_node6verifyEv', 1);
var __ZN11cgraph_node11verify_nodeEv = Module['__ZN11cgraph_node11verify_nodeEv'] = createExportWrapper('_ZN11cgraph_node11verify_nodeEv', 1);
var __ZN11symtab_node19verify_symtab_nodesEv = Module['__ZN11symtab_node19verify_symtab_nodesEv'] = createExportWrapper('_ZN11symtab_node19verify_symtab_nodesEv', 0);
var __Z36ipa_verify_edge_has_no_modificationsP11cgraph_edge = Module['__Z36ipa_verify_edge_has_no_modificationsP11cgraph_edge'] = createExportWrapper('_Z36ipa_verify_edge_has_no_modificationsP11cgraph_edge', 1);
var __ZN11cgraph_edge5debugEv = Module['__ZN11cgraph_edge5debugEv'] = createExportWrapper('_ZN11cgraph_edge5debugEv', 1);
var __ZN11cgraph_node5debugEv = Module['__ZN11cgraph_node5debugEv'] = createExportWrapper('_ZN11cgraph_node5debugEv', 1);
var __Z17debug_gimple_stmtP6gimple = Module['__Z17debug_gimple_stmtP6gimple'] = createExportWrapper('_Z17debug_gimple_stmtP6gimple', 1);
var __ZN11cgraph_node19verify_cgraph_nodesEv = Module['__ZN11cgraph_node19verify_cgraph_nodesEv'] = createExportWrapper('_ZN11cgraph_node19verify_cgraph_nodesEv', 0);
var __Z18dump_combine_statsP8_IO_FILE = Module['__Z18dump_combine_statsP8_IO_FILE'] = createExportWrapper('_Z18dump_combine_statsP8_IO_FILE', 1);
var __Z10dump_classP9table_elt = Module['__Z10dump_classP9table_elt'] = createExportWrapper('_Z10dump_classP9table_elt', 1);
var __Z13vcg_print_ddgP8_IO_FILEP3ddg = Module['__Z13vcg_print_ddgP8_IO_FILEP3ddg'] = createExportWrapper('_Z13vcg_print_ddgP8_IO_FILEP3ddg', 2);
var __Z12debug_regsetP11bitmap_head = Module['__Z12debug_regsetP11bitmap_head'] = createExportWrapper('_Z12debug_regsetP11bitmap_head', 1);
var __Z13df_insn_debugP8rtx_insnbP8_IO_FILE = Module['__Z13df_insn_debugP8rtx_insnbP8_IO_FILE'] = createExportWrapper('_Z13df_insn_debugP8rtx_insnbP8_IO_FILE', 3);
var __Z19df_insn_debug_regnoP8rtx_insnP8_IO_FILE = Module['__Z19df_insn_debug_regnoP8rtx_insnP8_IO_FILE'] = createExportWrapper('_Z19df_insn_debug_regnoP8rtx_insnP8_IO_FILE', 2);
var __Z14df_regno_debugjP8_IO_FILE = Module['__Z14df_regno_debugjP8_IO_FILE'] = createExportWrapper('_Z14df_regno_debugjP8_IO_FILE', 2);
var __Z12df_ref_debugP8df_ref_dP8_IO_FILE = Module['__Z12df_ref_debugP8df_ref_dP8_IO_FILE'] = createExportWrapper('_Z12df_ref_debugP8df_ref_dP8_IO_FILE', 2);
var __Z13debug_df_insnP8rtx_insn = Module['__Z13debug_df_insnP8rtx_insn'] = createExportWrapper('_Z13debug_df_insnP8rtx_insn', 1);
var __Z12debug_df_regP7rtx_def = Module['__Z12debug_df_regP7rtx_def'] = createExportWrapper('_Z12debug_df_regP7rtx_def', 1);
var __Z14debug_df_regnoj = Module['__Z14debug_df_regnoj'] = createExportWrapper('_Z14debug_df_regnoj', 1);
var __Z12debug_df_refP8df_ref_d = Module['__Z12debug_df_refP8df_ref_d'] = createExportWrapper('_Z12debug_df_refP8df_ref_d', 1);
var __Z14debug_df_defnoj = Module['__Z14debug_df_defnoj'] = createExportWrapper('_Z14debug_df_defnoj', 1);
var __Z14debug_df_usenoj = Module['__Z14debug_df_usenoj'] = createExportWrapper('_Z14debug_df_usenoj', 1);
var __Z14debug_df_chainP7df_link = Module['__Z14debug_df_chainP7df_link'] = createExportWrapper('_Z14debug_df_chainP7df_link', 1);
var __Z20debug_dominance_info13cdi_direction = Module['__Z20debug_dominance_info13cdi_direction'] = createExportWrapper('_Z20debug_dominance_info13cdi_direction', 1);
var __Z20debug_dominance_tree13cdi_directionP15basic_block_def = Module['__Z20debug_dominance_tree13cdi_directionP15basic_block_def'] = createExportWrapper('_Z20debug_dominance_tree13cdi_directionP15basic_block_def', 2);
var __Z10verify_dieP10die_struct = Module['__Z10verify_dieP10die_struct'] = createExportWrapper('_Z10verify_dieP10die_struct', 1);
var __Z21debug_dwarf_loc_descrP17dw_loc_descr_node = Module['__Z21debug_dwarf_loc_descrP17dw_loc_descr_node'] = createExportWrapper('_Z21debug_dwarf_loc_descrP17dw_loc_descr_node', 1);
var __Z15debug_dwarf_dieP10die_struct = Module['__Z15debug_dwarf_dieP10die_struct'] = createExportWrapper('_Z15debug_dwarf_dieP10die_struct', 1);
var __Z5debugR10die_struct = Module['__Z5debugR10die_struct'] = createExportWrapper('_Z5debugR10die_struct', 1);
var __Z5debugP10die_struct = Module['__Z5debugP10die_struct'] = createExportWrapper('_Z5debugP10die_struct', 1);
var __Z11debug_dwarfv = Module['__Z11debug_dwarfv'] = createExportWrapper('_Z11debug_dwarfv', 0);
var __Z18debug_generic_stmtP9tree_node = Module['__Z18debug_generic_stmtP9tree_node'] = createExportWrapper('_Z18debug_generic_stmtP9tree_node', 1);
var __Z11verify_typePK9tree_node = Module['__Z11verify_typePK9tree_node'] = createExportWrapper('_Z11verify_typePK9tree_node', 1);
var __Z18verify_rtl_sharingv = Module['__Z18verify_rtl_sharingv'] = createExportWrapper('_Z18verify_rtl_sharingv', 0);
var __Z14verify_eh_treeP8function = Module['__Z14verify_eh_treeP8function'] = createExportWrapper('_Z14verify_eh_treeP8function', 1);
var __Z13debug_eh_treeP8function = Module['__Z13debug_eh_treeP8function'] = createExportWrapper('_Z13debug_eh_treeP8function', 1);
var __Z28debug_find_var_in_block_treeP9tree_nodeS0_ = Module['__Z28debug_find_var_in_block_treeP9tree_nodeS0_'] = createExportWrapper('_Z28debug_find_var_in_block_treeP9tree_nodeS0_', 2);
var __Z5debugR6gimple = Module['__Z5debugR6gimple'] = createExportWrapper('_Z5debugR6gimple', 1);
var __Z5debugP6gimple = Module['__Z5debugP6gimple'] = createExportWrapper('_Z5debugP6gimple', 1);
var __Z16debug_gimple_seqP6gimple = Module['__Z16debug_gimple_seqP6gimple'] = createExportWrapper('_Z16debug_gimple_seqP6gimple', 1);
var __Z5debugR8gori_map = Module['__Z5debugR8gori_map'] = createExportWrapper('_Z5debugR8gori_map', 1);
var __Z17debug_seed_rangerR13gimple_ranger = Module['__Z17debug_seed_rangerR13gimple_ranger'] = createExportWrapper('_Z17debug_seed_rangerR13gimple_ranger', 1);
var __Z12debug_rangerv = Module['__Z12debug_rangerv'] = createExportWrapper('_Z12debug_rangerv', 0);
var __Z12debug_rangerRK3vecIP15basic_block_def7va_heap6vl_ptrE = Module['__Z12debug_rangerRK3vecIP15basic_block_def7va_heap6vl_ptrE'] = createExportWrapper('_Z12debug_rangerRK3vecIP15basic_block_def7va_heap6vl_ptrE', 1);
var __Z19debug_mapping_groupP17omp_mapping_group = Module['__Z19debug_mapping_groupP17omp_mapping_group'] = createExportWrapper('_Z19debug_mapping_groupP17omp_mapping_group', 1);
var __Z18debug_generic_exprP9tree_node = Module['__Z18debug_generic_exprP9tree_node'] = createExportWrapper('_Z18debug_generic_exprP9tree_node', 1);
var __Z15print_graph_cfgP8_IO_FILEP8function = Module['__Z15print_graph_cfgP8_IO_FILEP8function'] = createExportWrapper('_Z15print_graph_cfgP8_IO_FILEP8function', 2);
var __Z15print_graph_cfgP8_IO_FILEP8function9dump_flag = Module['__Z15print_graph_cfgP8_IO_FILEP8function9dump_flag'] = createExportWrapper('_Z15print_graph_cfgP8_IO_FILEP8function9dump_flag', 3);
var __ZN21ipa_argagg_value_list5debugEv = Module['__ZN21ipa_argagg_value_list5debugEv'] = createExportWrapper('_ZN21ipa_argagg_value_list5debugEv', 1);
var __Z29ipcp_verify_propagated_valuesv = Module['__Z29ipcp_verify_propagated_valuesv'] = createExportWrapper('_Z29ipcp_verify_propagated_valuesv', 0);
var __Z29ipcp_val_agg_replacement_ok_pP3vecI16ipa_argagg_value5va_gc8vl_embedEixP9tree_node = Module['__Z29ipcp_val_agg_replacement_ok_pP3vecI16ipa_argagg_value5va_gc8vl_embedEixP9tree_node'] = createExportWrapper('_Z29ipcp_val_agg_replacement_ok_pP3vecI16ipa_argagg_value5va_gc8vl_embedEixP9tree_node', 5);
var __Z29ipcp_val_agg_replacement_ok_pP3vecI16ipa_argagg_value5va_gc8vl_embedEix28ipa_polymorphic_call_context = Module['__Z29ipcp_val_agg_replacement_ok_pP3vecI16ipa_argagg_value5va_gc8vl_embedEix28ipa_polymorphic_call_context'] = createExportWrapper('_Z29ipcp_val_agg_replacement_ok_pP3vecI16ipa_argagg_value5va_gc8vl_embedEix28ipa_polymorphic_call_context', 5);
var __Z19debug_tree_odr_nameP9tree_nodeb = Module['__Z19debug_tree_odr_nameP9tree_nodeb'] = createExportWrapper('_Z19debug_tree_odr_nameP9tree_nodeb', 2);
var __Z20ipa_debug_fn_summaryP11cgraph_node = Module['__Z20ipa_debug_fn_summaryP11cgraph_node'] = createExportWrapper('_Z20ipa_debug_fn_summaryP11cgraph_node', 1);
var __ZNK28ipa_polymorphic_call_context5debugEv = Module['__ZNK28ipa_polymorphic_call_context5debugEv'] = createExportWrapper('_ZNK28ipa_polymorphic_call_context5debugEv', 1);
var __ZNK13ipa_predicate5debugEP3vecI9condition5va_gc8vl_embedE = Module['__ZNK13ipa_predicate5debugEP3vecI9condition5va_gc8vl_embedE'] = createExportWrapper('_ZNK13ipa_predicate5debugEP3vecI9condition5va_gc8vl_embedE', 2);
var __ZN7ipa_icf8sem_item4dumpEv = Module['__ZN7ipa_icf8sem_item4dumpEv'] = createExportWrapper('_ZN7ipa_icf8sem_item4dumpEv', 1);
var __Z5debugR16ira_allocno_copy = Module['__Z5debugR16ira_allocno_copy'] = createExportWrapper('_Z5debugR16ira_allocno_copy', 1);
var __Z5debugP16ira_allocno_copy = Module['__Z5debugP16ira_allocno_copy'] = createExportWrapper('_Z5debugP16ira_allocno_copy', 1);
var __Z5debugR11ira_allocno = Module['__Z5debugR11ira_allocno'] = createExportWrapper('_Z5debugR11ira_allocno', 1);
var __Z5debugP11ira_allocno = Module['__Z5debugP11ira_allocno'] = createExportWrapper('_Z5debugP11ira_allocno', 1);
var __Z18debug_hard_reg_set12HARD_REG_SET = Module['__Z18debug_hard_reg_set12HARD_REG_SET'] = createExportWrapper('_Z18debug_hard_reg_set12HARD_REG_SET', 1);
var __Z5debugR10live_range = Module['__Z5debugR10live_range'] = createExportWrapper('_Z5debugR10live_range', 1);
var __Z5debugP10live_range = Module['__Z5debugP10live_range'] = createExportWrapper('_Z5debugP10live_range', 1);
var __Z5debugR14lra_live_range = Module['__Z5debugR14lra_live_range'] = createExportWrapper('_Z5debugR14lra_live_range', 1);
var __Z5debugP14lra_live_range = Module['__Z5debugP14lra_live_range'] = createExportWrapper('_Z5debugP14lra_live_range', 1);
var __Z15debug_oacc_loopP9oacc_loop = Module['__Z15debug_oacc_loopP9oacc_loop'] = createExportWrapper('_Z15debug_oacc_loopP9oacc_loop', 1);
var __Z16debug_omp_regionP10omp_region = Module['__Z16debug_omp_regionP10omp_region'] = createExportWrapper('_Z16debug_omp_regionP10omp_region', 1);
var __Z21debug_all_omp_regionsv = Module['__Z21debug_all_omp_regionsv'] = createExportWrapper('_Z21debug_all_omp_regionsv', 0);
var __Z20debug_optab_libfuncsv = Module['__Z20debug_optab_libfuncsv'] = createExportWrapper('_Z20debug_optab_libfuncsv', 0);
var __Z10debug_passv = Module['__Z10debug_passv'] = createExportWrapper('_Z10debug_passv', 0);
var __Z30dump_data_dependence_relationsP8_IO_FILERK3vecIP24data_dependence_relation7va_heap6vl_ptrE = Module['__Z30dump_data_dependence_relationsP8_IO_FILERK3vecIP24data_dependence_relation7va_heap6vl_ptrE'] = createExportWrapper('_Z30dump_data_dependence_relationsP8_IO_FILERK3vecIP24data_dependence_relation7va_heap6vl_ptrE', 2);
var __Z15dump_propertiesP8_IO_FILEj = Module['__Z15dump_propertiesP8_IO_FILEj'] = createExportWrapper('_Z15dump_propertiesP8_IO_FILEj', 2);
var __Z16debug_propertiesj = Module['__Z16debug_propertiesj'] = createExportWrapper('_Z16debug_propertiesj', 1);
var __Z10verify_ssabb = Module['__Z10verify_ssabb'] = createExportWrapper('_Z10verify_ssabb', 2);
var __Z22verify_loop_closed_ssabP4loop = Module['__Z22verify_loop_closed_ssabP4loop'] = createExportWrapper('_Z22verify_loop_closed_ssabP4loop', 2);
var __Z19dump_active_pluginsP8_IO_FILE = Module['__Z19dump_active_pluginsP8_IO_FILE'] = createExportWrapper('_Z19dump_active_pluginsP8_IO_FILE', 1);
var __Z20debug_active_pluginsv = Module['__Z20debug_active_pluginsv'] = createExportWrapper('_Z20debug_active_pluginsv', 0);
var __Z5debugRK7rtx_def = Module['__Z5debugRK7rtx_def'] = createExportWrapper('_Z5debugRK7rtx_def', 1);
var __Z5debugPK7rtx_def = Module['__Z5debugPK7rtx_def'] = createExportWrapper('_Z5debugPK7rtx_def', 1);
var __Z5debugR3vecIP7rtx_def7va_heap6vl_ptrE = Module['__Z5debugR3vecIP7rtx_def7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugR3vecIP7rtx_def7va_heap6vl_ptrE', 1);
var __Z5debugP3vecIP7rtx_def7va_heap6vl_ptrE = Module['__Z5debugP3vecIP7rtx_def7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugP3vecIP7rtx_def7va_heap6vl_ptrE', 1);
var __Z5debugR3vecIP7rtx_def5va_gc8vl_embedE = Module['__Z5debugR3vecIP7rtx_def5va_gc8vl_embedE'] = createExportWrapper('_Z5debugR3vecIP7rtx_def5va_gc8vl_embedE', 1);
var __Z5debugP3vecIP7rtx_def5va_gc8vl_embedE = Module['__Z5debugP3vecIP7rtx_def5va_gc8vl_embedE'] = createExportWrapper('_Z5debugP3vecIP7rtx_def5va_gc8vl_embedE', 1);
var __Z5debugR3vecIP8rtx_insn7va_heap6vl_ptrE = Module['__Z5debugR3vecIP8rtx_insn7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugR3vecIP8rtx_insn7va_heap6vl_ptrE', 1);
var __Z5debugP3vecIP8rtx_insn7va_heap6vl_ptrE = Module['__Z5debugP3vecIP8rtx_insn7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugP3vecIP8rtx_insn7va_heap6vl_ptrE', 1);
var __Z5debugR3vecIP8rtx_insn5va_gc8vl_embedE = Module['__Z5debugR3vecIP8rtx_insn5va_gc8vl_embedE'] = createExportWrapper('_Z5debugR3vecIP8rtx_insn5va_gc8vl_embedE', 1);
var __Z5debugP3vecIP8rtx_insn5va_gc8vl_embedE = Module['__Z5debugP3vecIP8rtx_insn5va_gc8vl_embedE'] = createExportWrapper('_Z5debugP3vecIP8rtx_insn5va_gc8vl_embedE', 1);
var __Z5debugR8hash_setIP7rtx_defLb0E19default_hash_traitsIS1_EE = Module['__Z5debugR8hash_setIP7rtx_defLb0E19default_hash_traitsIS1_EE'] = createExportWrapper('_Z5debugR8hash_setIP7rtx_defLb0E19default_hash_traitsIS1_EE', 1);
var __Z5debugP8hash_setIP7rtx_defLb0E19default_hash_traitsIS1_EE = Module['__Z5debugP8hash_setIP7rtx_defLb0E19default_hash_traitsIS1_EE'] = createExportWrapper('_Z5debugP8hash_setIP7rtx_defLb0E19default_hash_traitsIS1_EE', 1);
var __Z5debugR8hash_setIP8rtx_insnLb0E19default_hash_traitsIS1_EE = Module['__Z5debugR8hash_setIP8rtx_insnLb0E19default_hash_traitsIS1_EE'] = createExportWrapper('_Z5debugR8hash_setIP8rtx_insnLb0E19default_hash_traitsIS1_EE', 1);
var __Z5debugP8hash_setIP8rtx_insnLb0E19default_hash_traitsIS1_EE = Module['__Z5debugP8hash_setIP8rtx_insnLb0E19default_hash_traitsIS1_EE'] = createExportWrapper('_Z5debugP8hash_setIP8rtx_insnLb0E19default_hash_traitsIS1_EE', 1);
var __Z14debug_rtx_listPK8rtx_insni = Module['__Z14debug_rtx_listPK8rtx_insni'] = createExportWrapper('_Z14debug_rtx_listPK8rtx_insni', 2);
var __Z15debug_rtx_rangePK8rtx_insnS1_ = Module['__Z15debug_rtx_rangePK8rtx_insnS1_'] = createExportWrapper('_Z15debug_rtx_rangePK8rtx_insnS1_', 2);
var __Z14debug_rtx_findPK8rtx_insni = Module['__Z14debug_rtx_findPK8rtx_insni'] = createExportWrapper('_Z14debug_rtx_findPK8rtx_insni', 2);
var __Z15debug_insn_slimPK8rtx_insn = Module['__Z15debug_insn_slimPK8rtx_insn'] = createExportWrapper('_Z15debug_insn_slimPK8rtx_insn', 1);
var __Z14debug_rtl_slimPK8rtx_insnS1_ii = Module['__Z14debug_rtl_slimPK8rtx_insnS1_ii'] = createExportWrapper('_Z14debug_rtl_slimPK8rtx_insnS1_ii', 4);
var __Z13debug_bb_slimP15basic_block_def = Module['__Z13debug_bb_slimP15basic_block_def'] = createExportWrapper('_Z13debug_bb_slimP15basic_block_def', 1);
var __Z15debug_bb_n_slimi = Module['__Z15debug_bb_n_slimi'] = createExportWrapper('_Z15debug_bb_n_slimi', 1);
var __Z9debug_rawRK9tree_node = Module['__Z9debug_rawRK9tree_node'] = createExportWrapper('_Z9debug_rawRK9tree_node', 1);
var __Z9debug_rawPK9tree_node = Module['__Z9debug_rawPK9tree_node'] = createExportWrapper('_Z9debug_rawPK9tree_node', 1);
var __Z5debugRK9tree_node = Module['__Z5debugRK9tree_node'] = createExportWrapper('_Z5debugRK9tree_node', 1);
var __Z5debugPK9tree_node = Module['__Z5debugPK9tree_node'] = createExportWrapper('_Z5debugPK9tree_node', 1);
var __Z10debug_headRK9tree_node = Module['__Z10debug_headRK9tree_node'] = createExportWrapper('_Z10debug_headRK9tree_node', 1);
var __Z10debug_headPK9tree_node = Module['__Z10debug_headPK9tree_node'] = createExportWrapper('_Z10debug_headPK9tree_node', 1);
var __Z10debug_bodyRK9tree_node = Module['__Z10debug_bodyRK9tree_node'] = createExportWrapper('_Z10debug_bodyRK9tree_node', 1);
var __Z10debug_bodyPK9tree_node = Module['__Z10debug_bodyPK9tree_node'] = createExportWrapper('_Z10debug_bodyPK9tree_node', 1);
var __Z9debug_rawR3vecIP9tree_node5va_gc8vl_embedE = Module['__Z9debug_rawR3vecIP9tree_node5va_gc8vl_embedE'] = createExportWrapper('_Z9debug_rawR3vecIP9tree_node5va_gc8vl_embedE', 1);
var __Z9debug_rawP3vecIP9tree_node5va_gc8vl_embedE = Module['__Z9debug_rawP3vecIP9tree_node5va_gc8vl_embedE'] = createExportWrapper('_Z9debug_rawP3vecIP9tree_node5va_gc8vl_embedE', 1);
var __Z5debugR3vecIP9tree_node7va_heap6vl_ptrE = Module['__Z5debugR3vecIP9tree_node7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugR3vecIP9tree_node7va_heap6vl_ptrE', 1);
var __Z5debugP3vecIP9tree_node7va_heap6vl_ptrE = Module['__Z5debugP3vecIP9tree_node7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugP3vecIP9tree_node7va_heap6vl_ptrE', 1);
var __Z5debugR3vecIP9tree_node5va_gc8vl_embedE = Module['__Z5debugR3vecIP9tree_node5va_gc8vl_embedE'] = createExportWrapper('_Z5debugR3vecIP9tree_node5va_gc8vl_embedE', 1);
var __Z5debugP3vecIP9tree_node5va_gc8vl_embedE = Module['__Z5debugP3vecIP9tree_node5va_gc8vl_embedE'] = createExportWrapper('_Z5debugP3vecIP9tree_node5va_gc8vl_embedE', 1);
var __Z5debugR8hash_setIP9tree_nodeLb0E19default_hash_traitsIS1_EE = Module['__Z5debugR8hash_setIP9tree_nodeLb0E19default_hash_traitsIS1_EE'] = createExportWrapper('_Z5debugR8hash_setIP9tree_nodeLb0E19default_hash_traitsIS1_EE', 1);
var __Z5debugP8hash_setIP9tree_nodeLb0E19default_hash_traitsIS1_EE = Module['__Z5debugP8hash_setIP9tree_nodeLb0E19default_hash_traitsIS1_EE'] = createExportWrapper('_Z5debugP8hash_setIP9tree_nodeLb0E19default_hash_traitsIS1_EE', 1);
var __Z5debugRK10real_value = Module['__Z5debugRK10real_value'] = createExportWrapper('_Z5debugRK10real_value', 1);
var __Z16debug_value_dataP10value_data = Module['__Z16debug_value_dataP10value_data'] = createExportWrapper('_Z16debug_value_dataP10value_data', 1);
var __Z22debug_reload_to_streamP8_IO_FILE = Module['__Z22debug_reload_to_streamP8_IO_FILE'] = createExportWrapper('_Z22debug_reload_to_streamP8_IO_FILE', 1);
var __Z12debug_reloadv = Module['__Z12debug_reloadv'] = createExportWrapper('_Z12debug_reloadv', 0);
var __Z5debugPKN7rtl_ssa11access_infoE = Module['__Z5debugPKN7rtl_ssa11access_infoE'] = createExportWrapper('_Z5debugPKN7rtl_ssa11access_infoE', 1);
var __Z5debugPKN7rtl_ssa8def_nodeE = Module['__Z5debugPKN7rtl_ssa8def_nodeE'] = createExportWrapper('_Z5debugPKN7rtl_ssa8def_nodeE', 1);
var __Z5debugRKN7rtl_ssa7def_muxE = Module['__Z5debugRKN7rtl_ssa7def_muxE'] = createExportWrapper('_Z5debugRKN7rtl_ssa7def_muxE', 1);
var __Z5debugRKN7rtl_ssa10def_lookupE = Module['__Z5debugRKN7rtl_ssa10def_lookupE'] = createExportWrapper('_Z5debugRKN7rtl_ssa10def_lookupE', 1);
var __Z5debugPKN7rtl_ssa22ebb_call_clobbers_infoE = Module['__Z5debugPKN7rtl_ssa22ebb_call_clobbers_infoE'] = createExportWrapper('_Z5debugPKN7rtl_ssa22ebb_call_clobbers_infoE', 1);
var __Z5debugPKN7rtl_ssa7bb_infoE = Module['__Z5debugPKN7rtl_ssa7bb_infoE'] = createExportWrapper('_Z5debugPKN7rtl_ssa7bb_infoE', 1);
var __Z5debugPKN7rtl_ssa8ebb_infoE = Module['__Z5debugPKN7rtl_ssa8ebb_infoE'] = createExportWrapper('_Z5debugPKN7rtl_ssa8ebb_infoE', 1);
var __Z5debugRKN7rtl_ssa11insn_changeE = Module['__Z5debugRKN7rtl_ssa11insn_changeE'] = createExportWrapper('_Z5debugRKN7rtl_ssa11insn_changeE', 1);
var __Z5debugPKN7rtl_ssa13function_infoE = Module['__Z5debugPKN7rtl_ssa13function_infoE'] = createExportWrapper('_Z5debugPKN7rtl_ssa13function_infoE', 1);
var __Z5debugPKN7rtl_ssa9insn_infoE = Module['__Z5debugPKN7rtl_ssa9insn_infoE'] = createExportWrapper('_Z5debugPKN7rtl_ssa9insn_infoE', 1);
var __Z8debug_dsj = Module['__Z8debug_dsj'] = createExportWrapper('_Z8debug_dsj', 1);
var __Z13debug_regionsv = Module['__Z13debug_regionsv'] = createExportWrapper('_Z13debug_regionsv', 0);
var __Z12debug_regioni = Module['__Z12debug_regioni'] = createExportWrapper('_Z12debug_regioni', 1);
var __Z15debug_candidatei = Module['__Z15debug_candidatei'] = createExportWrapper('_Z15debug_candidatei', 1);
var __Z16debug_candidatesi = Module['__Z16debug_candidatesi'] = createExportWrapper('_Z16debug_candidatesi', 1);
var __Z22debug_rgn_dependenciesi = Module['__Z22debug_rgn_dependenciesi'] = createExportWrapper('_Z22debug_rgn_dependenciesi', 1);
var __Z25dump_rgn_dependencies_dotPKc = Module['__Z25dump_rgn_dependencies_dotPKc'] = createExportWrapper('_Z25dump_rgn_dependencies_dotPKc', 1);
var __Z14debug_insn_rtxP7rtx_def = Module['__Z14debug_insn_rtxP7rtx_def'] = createExportWrapper('_Z14debug_insn_rtxP7rtx_def', 1);
var __Z5debugR9vinsn_def = Module['__Z5debugR9vinsn_def'] = createExportWrapper('_Z5debugR9vinsn_def', 1);
var __Z5debugP9vinsn_def = Module['__Z5debugP9vinsn_def'] = createExportWrapper('_Z5debugP9vinsn_def', 1);
var __Z13debug_verboseR9vinsn_def = Module['__Z13debug_verboseR9vinsn_def'] = createExportWrapper('_Z13debug_verboseR9vinsn_def', 1);
var __Z13debug_verboseP9vinsn_def = Module['__Z13debug_verboseP9vinsn_def'] = createExportWrapper('_Z13debug_verboseP9vinsn_def', 1);
var __Z11debug_vinsnP9vinsn_def = Module['__Z11debug_vinsnP9vinsn_def'] = createExportWrapper('_Z11debug_vinsnP9vinsn_def', 1);
var __Z10debug_exprP5_expr = Module['__Z10debug_exprP5_expr'] = createExportWrapper('_Z10debug_exprP5_expr', 1);
var __Z5debugR5_expr = Module['__Z5debugR5_expr'] = createExportWrapper('_Z5debugR5_expr', 1);
var __Z5debugP5_expr = Module['__Z5debugP5_expr'] = createExportWrapper('_Z5debugP5_expr', 1);
var __Z13debug_verboseR5_expr = Module['__Z13debug_verboseR5_expr'] = createExportWrapper('_Z13debug_verboseR5_expr', 1);
var __Z13debug_verboseP5_expr = Module['__Z13debug_verboseP5_expr'] = createExportWrapper('_Z13debug_verboseP5_expr', 1);
var __Z10debug_insnP8rtx_insn = Module['__Z10debug_insnP8rtx_insn'] = createExportWrapper('_Z10debug_insnP8rtx_insn', 1);
var __Z12debug_av_setP10_list_node = Module['__Z12debug_av_setP10_list_node'] = createExportWrapper('_Z12debug_av_setP10_list_node', 1);
var __Z12debug_lv_setP11bitmap_head = Module['__Z12debug_lv_setP11bitmap_head'] = createExportWrapper('_Z12debug_lv_setP11bitmap_head', 1);
var __Z11debug_ilistP10_list_node = Module['__Z11debug_ilistP10_list_node'] = createExportWrapper('_Z11debug_ilistP10_list_node', 1);
var __Z11debug_blistP10_list_node = Module['__Z11debug_blistP10_list_node'] = createExportWrapper('_Z11debug_blistP10_list_node', 1);
var __Z20debug_mem_addr_valueP7rtx_def = Module['__Z20debug_mem_addr_valueP7rtx_def'] = createExportWrapper('_Z20debug_mem_addr_valueP7rtx_def', 1);
var __Z5debugRK5sreal = Module['__Z5debugRK5sreal'] = createExportWrapper('_Z5debugRK5sreal', 1);
var __Z5debugPK5sreal = Module['__Z5debugPK5sreal'] = createExportWrapper('_Z5debugPK5sreal', 1);
var __Z9debug_rliP20record_layout_info_s = Module['__Z9debug_rliP20record_layout_info_s'] = createExportWrapper('_Z9debug_rliP20record_layout_info_s', 1);
var __Z9debug_affP8aff_tree = Module['__Z9debug_affP8aff_tree'] = createExportWrapper('_Z9debug_affP8aff_tree', 1);
var __Z15debug_cfg_statsv = Module['__Z15debug_cfg_statsv'] = createExportWrapper('_Z15debug_cfg_statsv', 0);
var __Z17verify_histogramsv = Module['__Z17verify_histogramsv'] = createExportWrapper('_Z17verify_histogramsv', 0);
var __Z11verify_seseP15basic_block_defS0_P3vecIS0_7va_heap6vl_ptrE = Module['__Z11verify_seseP15basic_block_defS0_P3vecIS0_7va_heap6vl_ptrE'] = createExportWrapper('_Z11verify_seseP15basic_block_defS0_P3vecIS0_7va_heap6vl_ptrE', 3);
var __Z14debug_functionP9tree_node9dump_flag = Module['__Z14debug_functionP9tree_node9dump_flag'] = createExportWrapper('_Z14debug_functionP9tree_node9dump_flag', 2);
var __Z5debugR4loop = Module['__Z5debugR4loop'] = createExportWrapper('_Z5debugR4loop', 1);
var __Z5debugP4loop = Module['__Z5debugP4loop'] = createExportWrapper('_Z5debugP4loop', 1);
var __Z13debug_verboseR4loop = Module['__Z13debug_verboseR4loop'] = createExportWrapper('_Z13debug_verboseR4loop', 1);
var __Z13debug_verboseP4loop = Module['__Z13debug_verboseP4loop'] = createExportWrapper('_Z13debug_verboseP4loop', 1);
var __Z11debug_loopsi = Module['__Z11debug_loopsi'] = createExportWrapper('_Z11debug_loopsi', 1);
var __Z10debug_loopP4loopi = Module['__Z10debug_loopP4loopi'] = createExportWrapper('_Z10debug_loopP4loopi', 2);
var __Z14debug_loop_numji = Module['__Z14debug_loop_numji'] = createExportWrapper('_Z14debug_loop_numji', 2);
var __Z15verify_eh_edgesP6gimple = Module['__Z15verify_eh_edgesP6gimple'] = createExportWrapper('_Z15verify_eh_edgesP6gimple', 1);
var __Z23verify_eh_dispatch_edgeP12geh_dispatch = Module['__Z23verify_eh_dispatch_edgeP12geh_dispatch'] = createExportWrapper('_Z23verify_eh_dispatch_edgeP12geh_dispatch', 1);
var __Z5debugR3vecIP14data_reference7va_heap6vl_ptrE = Module['__Z5debugR3vecIP14data_reference7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugR3vecIP14data_reference7va_heap6vl_ptrE', 1);
var __Z5debugP3vecIP14data_reference7va_heap6vl_ptrE = Module['__Z5debugP3vecIP14data_reference7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugP3vecIP14data_reference7va_heap6vl_ptrE', 1);
var __Z21debug_data_references3vecIP14data_reference7va_heap6vl_ptrE = Module['__Z21debug_data_references3vecIP14data_reference7va_heap6vl_ptrE'] = createExportWrapper('_Z21debug_data_references3vecIP14data_reference7va_heap6vl_ptrE', 1);
var __Z20debug_data_referenceP14data_reference = Module['__Z20debug_data_referenceP14data_reference'] = createExportWrapper('_Z20debug_data_referenceP14data_reference', 1);
var __Z5debugR14data_reference = Module['__Z5debugR14data_reference'] = createExportWrapper('_Z5debugR14data_reference', 1);
var __Z5debugP14data_reference = Module['__Z5debugP14data_reference'] = createExportWrapper('_Z5debugP14data_reference', 1);
var __Z20dump_affine_functionP8_IO_FILE3vecIP9tree_node7va_heap6vl_ptrE = Module['__Z20dump_affine_functionP8_IO_FILE3vecIP9tree_node7va_heap6vl_ptrE'] = createExportWrapper('_Z20dump_affine_functionP8_IO_FILE3vecIP9tree_node7va_heap6vl_ptrE', 2);
var __Z22dump_conflict_functionP8_IO_FILEP17conflict_function = Module['__Z22dump_conflict_functionP8_IO_FILEP17conflict_function'] = createExportWrapper('_Z22dump_conflict_functionP8_IO_FILEP17conflict_function', 2);
var __Z14dump_subscriptP8_IO_FILEP9subscript = Module['__Z14dump_subscriptP8_IO_FILEP9subscript'] = createExportWrapper('_Z14dump_subscriptP8_IO_FILEP9subscript', 2);
var __Z22print_direction_vectorP8_IO_FILEPxi = Module['__Z22print_direction_vectorP8_IO_FILEPxi'] = createExportWrapper('_Z22print_direction_vectorP8_IO_FILEPxi', 3);
var __Z17print_dir_vectorsP8_IO_FILE3vecIPx7va_heap6vl_ptrEi = Module['__Z17print_dir_vectorsP8_IO_FILE3vecIPx7va_heap6vl_ptrEi'] = createExportWrapper('_Z17print_dir_vectorsP8_IO_FILE3vecIPx7va_heap6vl_ptrEi', 3);
var __Z19print_lambda_vectorP8_IO_FILEPxi = Module['__Z19print_lambda_vectorP8_IO_FILEPxi'] = createExportWrapper('_Z19print_lambda_vectorP8_IO_FILEPxi', 3);
var __Z18print_dist_vectorsP8_IO_FILE3vecIPx7va_heap6vl_ptrEi = Module['__Z18print_dist_vectorsP8_IO_FILE3vecIPx7va_heap6vl_ptrEi'] = createExportWrapper('_Z18print_dist_vectorsP8_IO_FILE3vecIPx7va_heap6vl_ptrEi', 3);
var __Z29dump_data_dependence_relationP8_IO_FILEPK24data_dependence_relation = Module['__Z29dump_data_dependence_relationP8_IO_FILEPK24data_dependence_relation'] = createExportWrapper('_Z29dump_data_dependence_relationP8_IO_FILEPK24data_dependence_relation', 2);
var __Z30debug_data_dependence_relationPK24data_dependence_relation = Module['__Z30debug_data_dependence_relationPK24data_dependence_relation'] = createExportWrapper('_Z30debug_data_dependence_relationPK24data_dependence_relation', 1);
var __Z5debugR3vecIP24data_dependence_relation7va_heap6vl_ptrE = Module['__Z5debugR3vecIP24data_dependence_relation7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugR3vecIP24data_dependence_relation7va_heap6vl_ptrE', 1);
var __Z5debugP3vecIP24data_dependence_relation7va_heap6vl_ptrE = Module['__Z5debugP3vecIP24data_dependence_relation7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugP3vecIP24data_dependence_relation7va_heap6vl_ptrE', 1);
var __Z31debug_data_dependence_relations3vecIP24data_dependence_relation7va_heap6vl_ptrE = Module['__Z31debug_data_dependence_relations3vecIP24data_dependence_relation7va_heap6vl_ptrE'] = createExportWrapper('_Z31debug_data_dependence_relations3vecIP24data_dependence_relation7va_heap6vl_ptrE', 1);
var __Z21dump_dist_dir_vectorsP8_IO_FILE3vecIP24data_dependence_relation7va_heap6vl_ptrE = Module['__Z21dump_dist_dir_vectorsP8_IO_FILE3vecIP24data_dependence_relation7va_heap6vl_ptrE'] = createExportWrapper('_Z21dump_dist_dir_vectorsP8_IO_FILE3vecIP24data_dependence_relation7va_heap6vl_ptrE', 2);
var __Z9dump_ddrsP8_IO_FILE3vecIP24data_dependence_relation7va_heap6vl_ptrE = Module['__Z9dump_ddrsP8_IO_FILE3vecIP24data_dependence_relation7va_heap6vl_ptrE'] = createExportWrapper('_Z9dump_ddrsP8_IO_FILE3vecIP24data_dependence_relation7va_heap6vl_ptrE', 2);
var __Z10debug_ddrs3vecIP24data_dependence_relation7va_heap6vl_ptrE = Module['__Z10debug_ddrs3vecIP24data_dependence_relation7va_heap6vl_ptrE'] = createExportWrapper('_Z10debug_ddrs3vecIP24data_dependence_relation7va_heap6vl_ptrE', 1);
var __Z14debug_variableP9tree_node = Module['__Z14debug_variableP9tree_node'] = createExportWrapper('_Z14debug_variableP9tree_node', 1);
var __Z15debug_dfa_statsv = Module['__Z15debug_dfa_statsv'] = createExportWrapper('_Z15debug_dfa_statsv', 0);
var __Z15debug_find_treeP9tree_nodeS0_ = Module['__Z15debug_find_treeP9tree_nodeS0_'] = createExportWrapper('_Z15debug_find_treeP9tree_nodeS0_', 2);
var __Z14debug_decl_setP11bitmap_head = Module['__Z14debug_decl_setP11bitmap_head'] = createExportWrapper('_Z14debug_decl_setP11bitmap_head', 1);
var __Z16debug_defs_stacki = Module['__Z16debug_defs_stacki'] = createExportWrapper('_Z16debug_defs_stacki', 1);
var __Z14debug_currdefsv = Module['__Z14debug_currdefsv'] = createExportWrapper('_Z14debug_currdefsv', 0);
var __Z14debug_tree_ssav = Module['__Z14debug_tree_ssav'] = createExportWrapper('_Z14debug_tree_ssav', 0);
var __Z20debug_tree_ssa_statsv = Module['__Z20debug_tree_ssa_statsv'] = createExportWrapper('_Z20debug_tree_ssa_statsv', 0);
var __Z15debug_var_infosv = Module['__Z15debug_var_infosv'] = createExportWrapper('_Z15debug_var_infosv', 0);
var __Z23debug_names_replaced_byP9tree_node = Module['__Z23debug_names_replaced_byP9tree_node'] = createExportWrapper('_Z23debug_names_replaced_byP9tree_node', 1);
var __Z16debug_update_ssav = Module['__Z16debug_update_ssav'] = createExportWrapper('_Z16debug_update_ssav', 0);
var __Z16debug_rdg_vertexP5graphi = Module['__Z16debug_rdg_vertexP5graphi'] = createExportWrapper('_Z16debug_rdg_vertexP5graphi', 2);
var __Z9debug_rdgP5graph = Module['__Z9debug_rdgP5graph'] = createExportWrapper('_Z9debug_rdgP5graph', 1);
var __Z7dot_rdgP5graph = Module['__Z7dot_rdgP5graph'] = createExportWrapper('_Z7dot_rdgP5graph', 1);
var __Z20debug_rdg_partitionsRK3vecIP9partition7va_heap6vl_ptrE = Module['__Z20debug_rdg_partitionsRK3vecIP9partition7va_heap6vl_ptrE'] = createExportWrapper('_Z20debug_rdg_partitionsRK3vecIP9partition7va_heap6vl_ptrE', 1);
var __Z16debug_tree_chainP9tree_node = Module['__Z16debug_tree_chainP9tree_node'] = createExportWrapper('_Z16debug_tree_chainP9tree_node', 1);
var __Z24verify_sra_access_forestP6access = Module['__Z24verify_sra_access_forestP6access'] = createExportWrapper('_Z24verify_sra_access_forestP6access', 1);
var __Z29verify_all_sra_access_forestsv = Module['__Z29verify_all_sra_access_forestsv'] = createExportWrapper('_Z29verify_all_sra_access_forestsv', 0);
var __Z16debug_alias_infov = Module['__Z16debug_alias_infov'] = createExportWrapper('_Z16debug_alias_infov', 0);
var __Z5debugR11pt_solution = Module['__Z5debugR11pt_solution'] = createExportWrapper('_Z5debugR11pt_solution', 1);
var __Z5debugP11pt_solution = Module['__Z5debugP11pt_solution'] = createExportWrapper('_Z5debugP11pt_solution', 1);
var __Z24debug_points_to_info_forP9tree_node = Module['__Z24debug_points_to_info_forP9tree_node'] = createExportWrapper('_Z24debug_points_to_info_forP9tree_node', 1);
var __Z19debug_lattice_value16ccp_prop_value_t = Module['__Z19debug_lattice_value16ccp_prop_value_t'] = createExportWrapper('_Z19debug_lattice_value16ccp_prop_value_t', 1);
var __Z17debug_scope_blockP9tree_node9dump_flag = Module['__Z17debug_scope_blockP9tree_node9dump_flag'] = createExportWrapper('_Z17debug_scope_blockP9tree_node9dump_flag', 2);
var __Z18debug_scope_blocks9dump_flag = Module['__Z18debug_scope_blocks9dump_flag'] = createExportWrapper('_Z18debug_scope_blocks9dump_flag', 1);
var __Z5debugR8_var_map = Module['__Z5debugR8_var_map'] = createExportWrapper('_Z5debugR8_var_map', 1);
var __Z5debugP8_var_map = Module['__Z5debugP8_var_map'] = createExportWrapper('_Z5debugP8_var_map', 1);
var __Z5debugR16tree_live_info_d = Module['__Z5debugR16tree_live_info_d'] = createExportWrapper('_Z5debugR16tree_live_info_d', 1);
var __Z5debugP16tree_live_info_d = Module['__Z5debugP16tree_live_info_d'] = createExportWrapper('_Z5debugP16tree_live_info_d', 1);
var __ZN16operands_scanner19verify_ssa_operandsEv = Module['__ZN16operands_scanner19verify_ssa_operandsEv'] = createExportWrapper('_ZN16operands_scanner19verify_ssa_operandsEv', 1);
var __Z19verify_ssa_operandsP8functionP6gimple = Module['__Z19verify_ssa_operandsP8functionP6gimple'] = createExportWrapper('_Z19verify_ssa_operandsP8functionP6gimple', 2);
var __Z16verify_imm_linksP8_IO_FILEP9tree_node = Module['__Z16verify_imm_linksP8_IO_FILEP9tree_node'] = createExportWrapper('_Z16verify_imm_linksP8_IO_FILEP9tree_node', 2);
var __Z20debug_immediate_usesv = Module['__Z20debug_immediate_usesv'] = createExportWrapper('_Z20debug_immediate_usesv', 0);
var __Z24debug_immediate_uses_forP9tree_node = Module['__Z24debug_immediate_uses_forP9tree_node'] = createExportWrapper('_Z24debug_immediate_uses_forP9tree_node', 1);
var __Z14debug_pre_exprP10pre_expr_d = Module['__Z14debug_pre_exprP10pre_expr_d'] = createExportWrapper('_Z14debug_pre_exprP10pre_expr_d', 1);
var __Z16debug_bitmap_setP10bitmap_set = Module['__Z16debug_bitmap_setP10bitmap_set'] = createExportWrapper('_Z16debug_bitmap_setP10bitmap_set', 1);
var __Z21debug_bitmap_sets_forP15basic_block_def = Module['__Z21debug_bitmap_sets_forP15basic_block_def'] = createExportWrapper('_Z21debug_bitmap_sets_forP15basic_block_def', 1);
var __Z23debug_value_expressionsj = Module['__Z23debug_value_expressionsj'] = createExportWrapper('_Z23debug_value_expressionsj', 1);
var __Z17debug_range_entryP11range_entry = Module['__Z17debug_range_entryP11range_entry'] = createExportWrapper('_Z17debug_range_entryP11range_entry', 1);
var __Z16debug_ops_vector3vecIP13operand_entry7va_heap6vl_ptrE = Module['__Z16debug_ops_vector3vecIP13operand_entry7va_heap6vl_ptrE'] = createExportWrapper('_Z16debug_ops_vector3vecIP13operand_entry7va_heap6vl_ptrE', 1);
var __Z22debug_vn_reference_ops3vecI22vn_reference_op_struct7va_heap6vl_ptrE = Module['__Z22debug_vn_reference_ops3vecI22vn_reference_op_struct7va_heap6vl_ptrE'] = createExportWrapper('_Z22debug_vn_reference_ops3vecI22vn_reference_op_struct7va_heap6vl_ptrE', 1);
var __Z16dump_strlen_infoP8_IO_FILEP6gimpleP11range_query = Module['__Z16dump_strlen_infoP8_IO_FILEP6gimpleP11range_query'] = createExportWrapper('_Z16dump_strlen_infoP8_IO_FILEP6gimpleP11range_query', 3);
var __Z16debug_constraintP10constraint = Module['__Z16debug_constraintP10constraint'] = createExportWrapper('_Z16debug_constraintP10constraint', 1);
var __Z17debug_constraintsv = Module['__Z17debug_constraintsv'] = createExportWrapper('_Z17debug_constraintsv', 0);
var __Z22debug_constraint_graphv = Module['__Z22debug_constraint_graphv'] = createExportWrapper('_Z22debug_constraint_graphv', 0);
var __Z22debug_solution_for_varj = Module['__Z22debug_solution_for_varj'] = createExportWrapper('_Z22debug_solution_for_varj', 1);
var __Z23debug_sa_points_to_infov = Module['__Z23debug_sa_points_to_infov'] = createExportWrapper('_Z23debug_sa_points_to_infov', 0);
var __Z13debug_varinfoP13variable_info = Module['__Z13debug_varinfoP13variable_info'] = createExportWrapper('_Z13debug_varinfoP13variable_info', 1);
var __Z12debug_varmapv = Module['__Z12debug_varmapv'] = createExportWrapper('_Z12debug_varmapv', 0);
var __Z15debug_same_succv = Module['__Z15debug_same_succv'] = createExportWrapper('_Z15debug_same_succv', 0);
var __Z13debug_clusterP10bb_cluster = Module['__Z13debug_clusterP10bb_cluster'] = createExportWrapper('_Z13debug_clusterP10bb_cluster', 1);
var __Z9debug_terP8_IO_FILEP15temp_expr_table = Module['__Z9debug_terP8_IO_FILEP15temp_expr_table'] = createExportWrapper('_Z9debug_terP8_IO_FILEP15temp_expr_table', 2);
var __Z5debugRK3vecIP15basic_block_def7va_heap6vl_ptrE = Module['__Z5debugRK3vecIP15basic_block_def7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugRK3vecIP15basic_block_def7va_heap6vl_ptrE', 1);
var __Z5debugRK3vecIP16jump_thread_edge7va_heap6vl_ptrE = Module['__Z5debugRK3vecIP16jump_thread_edge7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugRK3vecIP16jump_thread_edge7va_heap6vl_ptrE', 1);
var __Z5debugPK3vecIP16jump_thread_edge7va_heap6vl_ptrE = Module['__Z5debugPK3vecIP16jump_thread_edge7va_heap6vl_ptrE'] = createExportWrapper('_Z5debugPK3vecIP16jump_thread_edge7va_heap6vl_ptrE', 1);
var __Z18verify_jump_threadPP15basic_block_defj = Module['__Z18verify_jump_threadPP15basic_block_defj'] = createExportWrapper('_Z18verify_jump_threadPP15basic_block_defj', 2);
var __Z24verify_ssaname_freelistsP8function = Module['__Z24verify_ssaname_freelistsP8function'] = createExportWrapper('_Z24verify_ssaname_freelistsP8function', 1);
var __Z5debugP9_slp_tree = Module['__Z5debugP9_slp_tree'] = createExportWrapper('_Z5debugP9_slp_tree', 1);
var __Z12dot_slp_treePKcP9_slp_tree = Module['__Z12dot_slp_treePKcP9_slp_tree'] = createExportWrapper('_Z12dot_slp_treePKcP9_slp_tree', 2);
var __Z5debugRK11Value_Range = Module['__Z5debugRK11Value_Range'] = createExportWrapper('_Z5debugRK11Value_Range', 1);
var __Z5debugPK6vrange = Module['__Z5debugPK6vrange'] = createExportWrapper('_Z5debugPK6vrange', 1);
var __Z5debugRK6vrange = Module['__Z5debugRK6vrange'] = createExportWrapper('_Z5debugRK6vrange', 1);
var __Z5debugPK9int_rangeILj1EE = Module['__Z5debugPK9int_rangeILj1EE'] = createExportWrapper('_Z5debugPK9int_rangeILj1EE', 1);
var __Z5debugRK9int_rangeILj1EE = Module['__Z5debugRK9int_rangeILj1EE'] = createExportWrapper('_Z5debugRK9int_rangeILj1EE', 1);
var __Z5debugRK19irange_storage_slot = Module['__Z5debugRK19irange_storage_slot'] = createExportWrapper('_Z5debugRK19irange_storage_slot', 1);
var __Z8debug_dvPv = Module['__Z8debug_dvPv'] = createExportWrapper('_Z8debug_dvPv', 1);
var __ZN12varpool_node5debugEv = Module['__ZN12varpool_node5debugEv'] = createExportWrapper('_ZN12varpool_node5debugEv', 1);
var __ZN12varpool_node13debug_varpoolEv = Module['__ZN12varpool_node13debug_varpoolEv'] = createExportWrapper('_ZN12varpool_node13debug_varpoolEv', 0);
var __Z5debugRK16generic_wide_intI16wide_int_storageE = Module['__Z5debugRK16generic_wide_intI16wide_int_storageE'] = createExportWrapper('_Z5debugRK16generic_wide_intI16wide_int_storageE', 1);
var __Z5debugPK16generic_wide_intI16wide_int_storageE = Module['__Z5debugPK16generic_wide_intI16wide_int_storageE'] = createExportWrapper('_Z5debugPK16generic_wide_intI16wide_int_storageE', 1);
var __Z5debugRK16generic_wide_intI22fixed_wide_int_storageILi576EEE = Module['__Z5debugRK16generic_wide_intI22fixed_wide_int_storageILi576EEE'] = createExportWrapper('_Z5debugRK16generic_wide_intI22fixed_wide_int_storageILi576EEE', 1);
var __Z5debugPK16generic_wide_intI22fixed_wide_int_storageILi576EEE = Module['__Z5debugPK16generic_wide_intI22fixed_wide_int_storageILi576EEE'] = createExportWrapper('_Z5debugPK16generic_wide_intI22fixed_wide_int_storageILi576EEE', 1);
var __ZNK3ana12call_details4dumpEb = Module['__ZNK3ana12call_details4dumpEb'] = createExportWrapper('_ZNK3ana12call_details4dumpEb', 2);
var __ZNK3ana12call_summary4dumpERKNS_15extrinsic_stateEb = Module['__ZNK3ana12call_summary4dumpERKNS_15extrinsic_stateEb'] = createExportWrapper('_ZNK3ana12call_summary4dumpERKNS_15extrinsic_stateEb', 3);
var __ZNK3ana19call_summary_replay4dumpEb = Module['__ZNK3ana19call_summary_replay4dumpEb'] = createExportWrapper('_ZNK3ana19call_summary_replay4dumpEb', 2);
var __ZNK3ana13checker_event5debugEv = Module['__ZNK3ana13checker_event5debugEv'] = createExportWrapper('_ZNK3ana13checker_event5debugEv', 1);
var __ZNK3ana12checker_path5debugEv = Module['__ZNK3ana12checker_path5debugEv'] = createExportWrapper('_ZNK3ana12checker_path5debugEv', 1);
var __ZNK3ana5range4dumpEv = Module['__ZNK3ana5range4dumpEv'] = createExportWrapper('_ZNK3ana5range4dumpEv', 1);
var __ZNK3ana14bounded_ranges4dumpEb = Module['__ZNK3ana14bounded_ranges4dumpEb'] = createExportWrapper('_ZNK3ana14bounded_ranges4dumpEb', 2);
var __ZNK3ana18constraint_manager4dumpEv = Module['__ZNK3ana18constraint_manager4dumpEv'] = createExportWrapper('_ZNK3ana18constraint_manager4dumpEv', 1);
var __ZN3ana5debugERKNS_18constraint_managerE = Module['__ZN3ana5debugERKNS_18constraint_managerE'] = createExportWrapper('_ZN3ana5debugERKNS_18constraint_managerE', 1);
var __ZNK3ana14one_way_id_mapINS_14equiv_class_idEE4dumpEv = Module['__ZNK3ana14one_way_id_mapINS_14equiv_class_idEE4dumpEv'] = createExportWrapper('_ZNK3ana14one_way_id_mapINS_14equiv_class_idEE4dumpEv', 1);
var __ZNK3ana13exploded_node4dumpERKNS_15extrinsic_stateE = Module['__ZNK3ana13exploded_node4dumpERKNS_15extrinsic_stateE'] = createExportWrapper('_ZNK3ana13exploded_node4dumpERKNS_15extrinsic_stateE', 2);
var __ZNK3ana29strongly_connected_components4dumpEv = Module['__ZNK3ana29strongly_connected_components4dumpEv'] = createExportWrapper('_ZNK3ana29strongly_connected_components4dumpEv', 1);
var __ZNK3ana13exploded_path4dumpEPKNS_15extrinsic_stateE = Module['__ZNK3ana13exploded_path4dumpEPKNS_15extrinsic_stateE'] = createExportWrapper('_ZNK3ana13exploded_path4dumpEPKNS_15extrinsic_stateE', 2);
var __ZNK3ana14exploded_graph17get_node_by_indexEi = Module['__ZNK3ana14exploded_graph17get_node_by_indexEi'] = createExportWrapper('_ZNK3ana14exploded_graph17get_node_by_indexEi', 2);
var __ZNK3ana13program_state4dumpERKNS_15extrinsic_stateEb = Module['__ZNK3ana13program_state4dumpERKNS_15extrinsic_stateEb'] = createExportWrapper('_ZNK3ana13program_state4dumpERKNS_15extrinsic_stateEb', 3);
var __ZNK3ana12region_model4dumpEb = Module['__ZNK3ana12region_model4dumpEb'] = createExportWrapper('_ZNK3ana12region_model4dumpEb', 2);
var __ZNK3ana13program_point4dumpEv = Module['__ZNK3ana13program_point4dumpEv'] = createExportWrapper('_ZNK3ana13program_point4dumpEv', 1);
var __ZNK3ana15extrinsic_state4dumpEv = Module['__ZNK3ana15extrinsic_state4dumpEv'] = createExportWrapper('_ZNK3ana15extrinsic_state4dumpEv', 1);
var __ZNK3ana12sm_state_map4dumpEb = Module['__ZNK3ana12sm_state_map4dumpEb'] = createExportWrapper('_ZNK3ana12sm_state_map4dumpEb', 2);
var __ZNK3ana6region4dumpEb = Module['__ZNK3ana6region4dumpEb'] = createExportWrapper('_ZNK3ana6region4dumpEb', 2);
var __ZNK3ana6region8get_descEb = Module['__ZNK3ana6region8get_descEb'] = createExportWrapper('_ZNK3ana6region8get_descEb', 3);
var __ZNK3ana6region15is_named_decl_pEPKc = Module['__ZNK3ana6region15is_named_decl_pEPKc'] = createExportWrapper('_ZNK3ana6region15is_named_decl_pEPKc', 2);
var __ZNK3ana13record_layout4dumpEv = Module['__ZNK3ana13record_layout4dumpEv'] = createExportWrapper('_ZNK3ana13record_layout4dumpEv', 1);
var __ZNK3ana19region_to_value_map4dumpEb = Module['__ZNK3ana19region_to_value_map4dumpEb'] = createExportWrapper('_ZNK3ana19region_to_value_map4dumpEb', 2);
var __ZNK3ana12region_model5debugEv = Module['__ZNK3ana12region_model5debugEv'] = createExportWrapper('_ZNK3ana12region_model5debugEv', 1);
var __ZNK3ana12model_merger4dumpEb = Module['__ZNK3ana12model_merger4dumpEb'] = createExportWrapper('_ZNK3ana12model_merger4dumpEb', 2);
var __Z5debugRKN3ana12region_modelE = Module['__Z5debugRKN3ana12region_modelE'] = createExportWrapper('_Z5debugRKN3ana12region_modelE', 1);
var __ZNK3ana17reachable_regions4dumpEv = Module['__ZNK3ana17reachable_regions4dumpEv'] = createExportWrapper('_ZNK3ana17reachable_regions4dumpEv', 1);
var __ZNK3ana13uncertainty_t4dumpEb = Module['__ZNK3ana13uncertainty_t4dumpEb'] = createExportWrapper('_ZNK3ana13uncertainty_t4dumpEb', 2);
var __ZNK3ana11binding_key4dumpEb = Module['__ZNK3ana11binding_key4dumpEb'] = createExportWrapper('_ZNK3ana11binding_key4dumpEb', 2);
var __ZNK3ana9bit_range4dumpEv = Module['__ZNK3ana9bit_range4dumpEv'] = createExportWrapper('_ZNK3ana9bit_range4dumpEv', 1);
var __ZNK3ana10byte_range4dumpEv = Module['__ZNK3ana10byte_range4dumpEv'] = createExportWrapper('_ZNK3ana10byte_range4dumpEv', 1);
var __ZNK3ana11binding_map4dumpEb = Module['__ZNK3ana11binding_map4dumpEb'] = createExportWrapper('_ZNK3ana11binding_map4dumpEb', 2);
var __ZNK3ana15binding_cluster4dumpEb = Module['__ZNK3ana15binding_cluster4dumpEb'] = createExportWrapper('_ZNK3ana15binding_cluster4dumpEb', 2);
var __ZNK3ana5store4dumpEb = Module['__ZNK3ana5store4dumpEb'] = createExportWrapper('_ZNK3ana5store4dumpEb', 2);
var __ZNK3ana9superedge4dumpEv = Module['__ZNK3ana9superedge4dumpEv'] = createExportWrapper('_ZNK3ana9superedge4dumpEv', 1);
var __ZNK3ana6svalue4dumpEb = Module['__ZNK3ana6svalue4dumpEb'] = createExportWrapper('_ZNK3ana6svalue4dumpEb', 2);
var _main = Module['_main'] = createExportWrapper('__main_argc_argv', 2);
var __Z5debugP15diagnostic_path = Module['__Z5debugP15diagnostic_path'] = createExportWrapper('_Z5debugP15diagnostic_path', 1);
var __Z9debug_rawR17simple_bitmap_def = Module['__Z9debug_rawR17simple_bitmap_def'] = createExportWrapper('_Z9debug_rawR17simple_bitmap_def', 1);
var __Z9debug_rawP17simple_bitmap_def = Module['__Z9debug_rawP17simple_bitmap_def'] = createExportWrapper('_Z9debug_rawP17simple_bitmap_def', 1);
var __Z12debug_bitmapPK17simple_bitmap_def = Module['__Z12debug_bitmapPK17simple_bitmap_def'] = createExportWrapper('_Z12debug_bitmapPK17simple_bitmap_def', 1);
var __Z5debugR17simple_bitmap_def = Module['__Z5debugR17simple_bitmap_def'] = createExportWrapper('_Z5debugR17simple_bitmap_def', 1);
var __Z5debugP17simple_bitmap_def = Module['__Z5debugP17simple_bitmap_def'] = createExportWrapper('_Z5debugP17simple_bitmap_def', 1);
var _strerror = createExportWrapper('strerror', 1);
var ___funcs_on_exit = createExportWrapper('__funcs_on_exit', 0);
var _fflush = createExportWrapper('fflush', 1);
var _emscripten_builtin_memalign = createExportWrapper('emscripten_builtin_memalign', 2);
var __emscripten_tempret_set = createExportWrapper('_emscripten_tempret_set', 1);
var _emscripten_stack_init = () => (_emscripten_stack_init = wasmExports['emscripten_stack_init'])();
var _emscripten_stack_get_free = () => (_emscripten_stack_get_free = wasmExports['emscripten_stack_get_free'])();
var _emscripten_stack_get_base = () => (_emscripten_stack_get_base = wasmExports['emscripten_stack_get_base'])();
var _emscripten_stack_get_end = () => (_emscripten_stack_get_end = wasmExports['emscripten_stack_get_end'])();
var __emscripten_stack_restore = (a0) => (__emscripten_stack_restore = wasmExports['_emscripten_stack_restore'])(a0);
var __emscripten_stack_alloc = (a0) => (__emscripten_stack_alloc = wasmExports['_emscripten_stack_alloc'])(a0);
var _emscripten_stack_get_current = () => (_emscripten_stack_get_current = wasmExports['emscripten_stack_get_current'])();
var dynCall_iiijiii = Module['dynCall_iiijiii'] = createExportWrapper('dynCall_iiijiii', 8);
var dynCall_jj = Module['dynCall_jj'] = createExportWrapper('dynCall_jj', 3);
var dynCall_viij = Module['dynCall_viij'] = createExportWrapper('dynCall_viij', 5);
var dynCall_ji = Module['dynCall_ji'] = createExportWrapper('dynCall_ji', 2);
var dynCall_iiiji = Module['dynCall_iiiji'] = createExportWrapper('dynCall_iiiji', 6);
var dynCall_iiijj = Module['dynCall_iiijj'] = createExportWrapper('dynCall_iiijj', 7);
var dynCall_iijji = Module['dynCall_iijji'] = createExportWrapper('dynCall_iijji', 7);
var dynCall_viijji = Module['dynCall_viijji'] = createExportWrapper('dynCall_viijji', 8);
var dynCall_iiij = Module['dynCall_iiij'] = createExportWrapper('dynCall_iiij', 5);
var dynCall_viji = Module['dynCall_viji'] = createExportWrapper('dynCall_viji', 5);
var dynCall_viiij = Module['dynCall_viiij'] = createExportWrapper('dynCall_viiij', 6);
var dynCall_ijj = Module['dynCall_ijj'] = createExportWrapper('dynCall_ijj', 5);
var dynCall_jij = Module['dynCall_jij'] = createExportWrapper('dynCall_jij', 4);
var dynCall_iij = Module['dynCall_iij'] = createExportWrapper('dynCall_iij', 4);
var dynCall_ijiii = Module['dynCall_ijiii'] = createExportWrapper('dynCall_ijiii', 6);
var dynCall_jji = Module['dynCall_jji'] = createExportWrapper('dynCall_jji', 4);
var dynCall_j = Module['dynCall_j'] = createExportWrapper('dynCall_j', 1);
var dynCall_jii = Module['dynCall_jii'] = createExportWrapper('dynCall_jii', 3);
var dynCall_jiij = Module['dynCall_jiij'] = createExportWrapper('dynCall_jiij', 5);
var dynCall_iiji = Module['dynCall_iiji'] = createExportWrapper('dynCall_iiji', 5);
var dynCall_jiji = Module['dynCall_jiji'] = createExportWrapper('dynCall_jiji', 5);
var _debug_rtx_count = Module['_debug_rtx_count'] = 20932460;

// include: postamble.js
// === Auto-generated postamble setup entry stuff ===

Module['addRunDependency'] = addRunDependency;
Module['removeRunDependency'] = removeRunDependency;
Module['callMain'] = callMain;
Module['FS_createPreloadedFile'] = FS_createPreloadedFile;
Module['FS_unlink'] = FS_unlink;
Module['FS_createPath'] = FS_createPath;
Module['FS_createDevice'] = FS_createDevice;
Module['FS'] = FS;
Module['FS_createDataFile'] = FS_createDataFile;
Module['FS_createLazyFile'] = FS_createLazyFile;
var missingLibrarySymbols = [
  'writeI53ToI64',
  'writeI53ToI64Clamped',
  'writeI53ToI64Signaling',
  'writeI53ToU64Clamped',
  'writeI53ToU64Signaling',
  'readI53FromI64',
  'readI53FromU64',
  'convertI32PairToI53',
  'convertU32PairToI53',
  'getTempRet0',
  'setTempRet0',
  'inetPton4',
  'inetNtop4',
  'inetPton6',
  'inetNtop6',
  'readSockaddr',
  'writeSockaddr',
  'emscriptenLog',
  'readEmAsmArgs',
  'jstoi_q',
  'listenOnce',
  'autoResumeAudioContext',
  'dynCallLegacy',
  'getDynCaller',
  'dynCall',
  'runtimeKeepalivePush',
  'runtimeKeepalivePop',
  'callUserCallback',
  'maybeExit',
  'asmjsMangle',
  'HandleAllocator',
  'getNativeTypeSize',
  'STACK_SIZE',
  'STACK_ALIGN',
  'POINTER_SIZE',
  'ASSERTIONS',
  'getCFunc',
  'ccall',
  'cwrap',
  'uleb128Encode',
  'sigToWasmTypes',
  'generateFuncType',
  'convertJsFunctionToWasm',
  'getEmptyTableSlot',
  'updateTableMap',
  'getFunctionAddress',
  'addFunction',
  'removeFunction',
  'reallyNegative',
  'unSign',
  'strLen',
  'reSign',
  'formatString',
  'intArrayToString',
  'AsciiToString',
  'UTF16ToString',
  'stringToUTF16',
  'lengthBytesUTF16',
  'UTF32ToString',
  'stringToUTF32',
  'lengthBytesUTF32',
  'stringToNewUTF8',
  'writeArrayToMemory',
  'registerKeyEventCallback',
  'maybeCStringToJsString',
  'findEventTarget',
  'getBoundingClientRect',
  'fillMouseEventData',
  'registerMouseEventCallback',
  'registerWheelEventCallback',
  'registerUiEventCallback',
  'registerFocusEventCallback',
  'fillDeviceOrientationEventData',
  'registerDeviceOrientationEventCallback',
  'fillDeviceMotionEventData',
  'registerDeviceMotionEventCallback',
  'screenOrientation',
  'fillOrientationChangeEventData',
  'registerOrientationChangeEventCallback',
  'fillFullscreenChangeEventData',
  'registerFullscreenChangeEventCallback',
  'JSEvents_requestFullscreen',
  'JSEvents_resizeCanvasForFullscreen',
  'registerRestoreOldStyle',
  'hideEverythingExceptGivenElement',
  'restoreHiddenElements',
  'setLetterbox',
  'softFullscreenResizeWebGLRenderTarget',
  'doRequestFullscreen',
  'fillPointerlockChangeEventData',
  'registerPointerlockChangeEventCallback',
  'registerPointerlockErrorEventCallback',
  'requestPointerLock',
  'fillVisibilityChangeEventData',
  'registerVisibilityChangeEventCallback',
  'registerTouchEventCallback',
  'fillGamepadEventData',
  'registerGamepadEventCallback',
  'registerBeforeUnloadEventCallback',
  'fillBatteryEventData',
  'battery',
  'registerBatteryEventCallback',
  'setCanvasElementSize',
  'getCanvasElementSize',
  'convertPCtoSourceLocation',
  'checkWasiClock',
  'wasiRightsToMuslOFlags',
  'wasiOFlagsToMuslOFlags',
  'safeSetTimeout',
  'setImmediateWrapped',
  'safeRequestAnimationFrame',
  'clearImmediateWrapped',
  'polyfillSetImmediate',
  'registerPostMainLoop',
  'registerPreMainLoop',
  'getPromise',
  'makePromise',
  'idsToPromises',
  'makePromiseCallback',
  'Browser_asyncPrepareDataCounter',
  'arraySum',
  'addDays',
  'getSocketFromFD',
  'getSocketAddress',
  'FS_mkdirTree',
  '_setNetworkCallback',
  'heapObjectForWebGLType',
  'toTypedArrayIndex',
  'webgl_enable_ANGLE_instanced_arrays',
  'webgl_enable_OES_vertex_array_object',
  'webgl_enable_WEBGL_draw_buffers',
  'webgl_enable_WEBGL_multi_draw',
  'webgl_enable_EXT_polygon_offset_clamp',
  'webgl_enable_EXT_clip_control',
  'webgl_enable_WEBGL_polygon_mode',
  'emscriptenWebGLGet',
  'computeUnpackAlignedImageSize',
  'colorChannelsInGlTextureFormat',
  'emscriptenWebGLGetTexPixelData',
  'emscriptenWebGLGetUniform',
  'webglGetUniformLocation',
  'webglPrepareUniformLocationsBeforeFirstUse',
  'webglGetLeftBracePos',
  'emscriptenWebGLGetVertexAttrib',
  '__glGetActiveAttribOrUniform',
  'writeGLArray',
  'registerWebGlEventCallback',
  'runAndAbortIfError',
  'ALLOC_NORMAL',
  'ALLOC_STACK',
  'allocate',
  'writeStringToMemory',
  'writeAsciiToMemory',
  'setErrNo',
  'demangle',
  'stackTrace',
];
missingLibrarySymbols.forEach(missingLibrarySymbol)

var unexportedSymbols = [
  'run',
  'addOnPreRun',
  'addOnInit',
  'addOnPreMain',
  'addOnExit',
  'addOnPostRun',
  'out',
  'err',
  'abort',
  'wasmMemory',
  'wasmExports',
  'writeStackCookie',
  'checkStackCookie',
  'convertI32PairToI53Checked',
  'stackSave',
  'stackRestore',
  'stackAlloc',
  'ptrToString',
  'zeroMemory',
  'exitJS',
  'getHeapMax',
  'growMemory',
  'ENV',
  'ERRNO_CODES',
  'strError',
  'DNS',
  'Protocols',
  'Sockets',
  'timers',
  'warnOnce',
  'readEmAsmArgsArray',
  'jstoi_s',
  'getExecutableName',
  'handleException',
  'keepRuntimeAlive',
  'asyncLoad',
  'alignMemory',
  'mmapAlloc',
  'wasmTable',
  'noExitRuntime',
  'freeTableIndexes',
  'functionsInTableMap',
  'setValue',
  'getValue',
  'PATH',
  'PATH_FS',
  'UTF8Decoder',
  'UTF8ArrayToString',
  'UTF8ToString',
  'stringToUTF8Array',
  'stringToUTF8',
  'lengthBytesUTF8',
  'intArrayFromString',
  'stringToAscii',
  'UTF16Decoder',
  'stringToUTF8OnStack',
  'JSEvents',
  'specialHTMLTargets',
  'findCanvasEventTarget',
  'currentFullscreenStrategy',
  'restoreOldWindowedStyle',
  'jsStackTrace',
  'getCallstack',
  'UNWIND_CACHE',
  'ExitStatus',
  'getEnvStrings',
  'doReadv',
  'doWritev',
  'initRandomFill',
  'randomFill',
  'promiseMap',
  'Browser',
  'getPreloadedImageData__data',
  'wget',
  'MONTH_DAYS_REGULAR',
  'MONTH_DAYS_LEAP',
  'MONTH_DAYS_REGULAR_CUMULATIVE',
  'MONTH_DAYS_LEAP_CUMULATIVE',
  'isLeapYear',
  'ydayFromDate',
  'SYSCALLS',
  'preloadPlugins',
  'FS_modeStringToFlags',
  'FS_getMode',
  'FS_stdin_getChar_buffer',
  'FS_stdin_getChar',
  'FS_readFile',
  'MEMFS',
  'TTY',
  'PIPEFS',
  'SOCKFS',
  'tempFixedLengthArray',
  'miniTempWebGLFloatBuffers',
  'miniTempWebGLIntBuffers',
  'GL',
  'AL',
  'GLUT',
  'EGL',
  'GLEW',
  'IDBStore',
  'SDL',
  'SDL_gfx',
  'allocateUTF8',
  'allocateUTF8OnStack',
  'print',
  'printErr',
];
unexportedSymbols.forEach(unexportedRuntimeSymbol);



var calledRun;

dependenciesFulfilled = function runCaller() {
  // If run has never been called, and we should call run (INVOKE_RUN is true, and Module.noInitialRun is not false)
  if (!calledRun) run();
  if (!calledRun) dependenciesFulfilled = runCaller; // try this again later, after new deps are fulfilled
};

function callMain(args = []) {
  assert(runDependencies == 0, 'cannot call main when async dependencies remain! (listen on Module["onRuntimeInitialized"])');
  assert(__ATPRERUN__.length == 0, 'cannot call main when preRun functions remain to be called');

  var entryFunction = _main;

  args.unshift(thisProgram);

  var argc = args.length;
  var argv = stackAlloc((argc + 1) * 4);
  var argv_ptr = argv;
  args.forEach((arg) => {
    HEAPU32[((argv_ptr)>>2)] = stringToUTF8OnStack(arg);
    argv_ptr += 4;
  });
  HEAPU32[((argv_ptr)>>2)] = 0;

  try {

    var ret = entryFunction(argc, argv);

    // if we're not running an evented main loop, it's time to exit
    exitJS(ret, /* implicit = */ true);
    return ret;
  }
  catch (e) {
    return handleException(e);
  }
}

function stackCheckInit() {
  // This is normally called automatically during __wasm_call_ctors but need to
  // get these values before even running any of the ctors so we call it redundantly
  // here.
  _emscripten_stack_init();
  // TODO(sbc): Move writeStackCookie to native to to avoid this.
  writeStackCookie();
}

function run(args = arguments_) {

  if (runDependencies > 0) {
    return;
  }

  stackCheckInit();

  preRun();

  // a preRun added a dependency, run will be called later
  if (runDependencies > 0) {
    return;
  }

  function doRun() {
    // run may have just been called through dependencies being fulfilled just in this very frame,
    // or while the async setStatus time below was happening
    if (calledRun) return;
    calledRun = true;
    Module['calledRun'] = true;

    if (ABORT) return;

    initRuntime();

    preMain();

    readyPromiseResolve(Module);
    Module['onRuntimeInitialized']?.();

    if (shouldRunNow) callMain(args);

    postRun();
  }

  if (Module['setStatus']) {
    Module['setStatus']('Running...');
    setTimeout(() => {
      setTimeout(() => Module['setStatus'](''), 1);
      doRun();
    }, 1);
  } else
  {
    doRun();
  }
  checkStackCookie();
}

if (Module['preInit']) {
  if (typeof Module['preInit'] == 'function') Module['preInit'] = [Module['preInit']];
  while (Module['preInit'].length > 0) {
    Module['preInit'].pop()();
  }
}

// shouldRunNow refers to calling main(), not run().
var shouldRunNow = false;

if (Module['noInitialRun']) shouldRunNow = false;

run();

// end include: postamble.js

// include: postamble_modularize.js
// In MODULARIZE mode we wrap the generated code in a factory function
// and return either the Module itself, or a promise of the module.
//
// We assign to the `moduleRtn` global here and configure closure to see
// this as and extern so it won't get minified.

moduleRtn = readyPromise;

// Assertion for attempting to access module properties on the incoming
// moduleArg.  In the past we used this object as the prototype of the module
// and assigned properties to it, but now we return a distinct object.  This
// keeps the instance private until it is ready (i.e the promise has been
// resolved).
for (const prop of Object.keys(Module)) {
  if (!(prop in moduleArg)) {
    Object.defineProperty(moduleArg, prop, {
      configurable: true,
      get() {
        abort(`Access to module property ('${prop}') is no longer possible via the module constructor argument; Instead, use the result of the module constructor.`)
      }
    });
  }
}
// end include: postamble_modularize.js



  return moduleRtn;
}
);
})();
if (typeof exports === 'object' && typeof module === 'object') {
  module.exports = makeTool;
  // This default export looks redundant, but it allows TS to import this
  // commonjs style module.
  module.exports.default = makeTool;
} else if (typeof define === 'function' && define['amd'])
  define([], () => makeTool);
