function bucketSort(items){
  const bins=[]
  for(const row of items)(bins[row.value]??=[]).push(row)
  let index=0
  for(const group of bins)if(group)for(const row of group)items[index++]=row
}
