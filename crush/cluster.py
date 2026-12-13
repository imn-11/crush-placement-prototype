"""Cluster map: root -> racks -> disks, with weights (paper section 3.1).

    Based on Section 3.1 (Hierarchical Cluster Map):
    CRUSH represents storage devices as leaves in a hierarchy where each device has a unique identifier and a weight 
    that determines its relative share of data placement
"""


class Disk:
    """
    -------------------------------------------------------------------------------------------------------
        we tried to represent each storage device as a leaf in the cluster hierarchy.
        We assigned each disk a unique ID and a weight to control its relative contribution to data placement
    --------------------------------------------------------------------------------------------------------
    """
    def __init__(self, disk_id, weight=1.0):
        self.id, self.weight = disk_id, weight

    def __repr__(self):
        return f"disk{self.id}"




class Rack:
    """
    -------------------------------------------------------------------------------------------------------
        Following the hierarchical structure described in Section 3.1, we divided the cluster into racks, 
        with each rack acting as a bucket containing several disks
    -------------------------------------------------------------------------------------------------------
    """
    def __init__(self, rack_id, disks):
        self.id, self.disks = rack_id, disks

    
    # Here we calculated each rack's weight by summing the weights of all the disks it contains
    # This allows the rack weight to reflect the total capacity represented by its child devices
    @property
    def weight(self):  # bucket weight = sum of item weights
        return sum(d.weight for d in self.disks)

    def __repr__(self):
        return f"rack{self.id}"




class ClusterMap:
    """
    -------------------------------------------------------------------------------------------------------
        We implemented ClusterMap as the root of our hierarchy, 
        responsible for keeping track of all racks in the cluster
    -------------------------------------------------------------------------------------------------------
    """
    def __init__(self, racks):
        self.racks = racks
        # Following Section 3.3 (Map Changes and Data Movement) we chose to keep failed disks
        # in the hierarchy and mark them as unavailable instead of removing them completely 
        # to avoid unnecessary modifications to the cluster map
        self.failed = set()  

    
    # We calculated the total cluster weight by adding the weights of all racks 
    # This value will be used by the placement algorithm when distributing data
    
    @property
    def total_weight(self):
        return sum(r.weight for r in self.racks)

    
    # This helper function is added to retrieve all disks across the different racks, 
    # making them easier to access during placement and failure evaluation    
    def all_disks(self):
        return [d for r in self.racks for d in r.disks]




def build_cluster(n_racks, disks_per_rack, hetero=False):
    """
    -------------------------------------------------------------------------------------------------------
        Here we implemented the function that generates a cluster automatically, with a configurable number 
        of racks and disks per rack, instead of defining them manually but we limited the hierarchy to 
        two levels (Rack -> Disk) to match the requirements of our simplified prototype
    -------------------------------------------------------------------------------------------------------
    """
    racks, did = [], 0
    for rid in range(n_racks):
        disks = []
        for _ in range(disks_per_rack):
            
            # To experiment with heterogeneous storage devices, we introduced two different disk weights
            # Disks belonging to even-numbered racks receive weight 2, while disks in odd-numbered racks receive weight 1
            # This is our own simulation configuration, inspired by the weighted distribution mechanism described in 
            # Section 3.1 (Hierarchical Cluster Map)
            
            w = 2.0 if (hetero and rid % 2 == 0) else 1.0
            disks.append(Disk(did, w))
            did += 1
        racks.append(Rack(rid, disks))
    return ClusterMap(racks)
