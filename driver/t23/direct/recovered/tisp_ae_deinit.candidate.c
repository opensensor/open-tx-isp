void *tisp_ae_deinit(void *arg1)
{
	void **base = (void **)arg1;
	void **cursor = base;
	void *slot;
	void *sym;
	void *result;

	slot = *cursor;
	sym = (void *)&mdns_y_dtb_div_opt_array;
	slot = (void *)((char *)slot + 36);
	*cursor = slot;
	private_kfree((char *)base + (unsigned long)slot);

	slot = *cursor;
	sym = (void *)&mdns_y_dtb_squ_en_array;
	slot = (void *)((char *)slot + 36);
	*cursor = slot;
	private_kfree((char *)base + (unsigned long)slot);

	slot = *cursor;
	sym = (void *)&mdns_y_dtb_squ_div_opt_array;
	slot = (void *)((char *)slot + 36);
	*cursor = slot;
	private_kfree((char *)base + (unsigned long)slot);

	slot = *cursor;
	sym = (void *)&mdns_y_ass_win_opt_array;
	slot = (void *)((char *)slot + 36);
	*cursor = slot;
	private_kfree((char *)base + (unsigned long)slot);

	slot = *cursor;
	sym = (void *)&mdns_y_ass_div_opt_array;
	slot = (void *)((char *)slot + 36);
	*cursor = slot;
	result = private_kfree((char *)base + (unsigned long)slot);

	return result;
}
