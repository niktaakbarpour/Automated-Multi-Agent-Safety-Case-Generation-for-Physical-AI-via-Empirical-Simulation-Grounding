"""Shared publication style for Physical AI safety case figures."""
import matplotlib as mpl
COLORS = {'navy':'#253858','blue':'#4477AA','teal':'#228833','orange':'#EE7733','purple':'#AA3377','lightblue':'#DCE8F3','gray':'#B8BEC7','dark':'#242832','white':'#FFFFFF','pale_green':'#EAF3EC','pale_orange':'#FBEEE5','pale_purple':'#F3EAF0','grid':'#E3E7EC'}
def apply(presentation=False):
    scale = 1.28 if presentation else 1.0
    mpl.rcParams.update({'font.family':'DejaVu Sans','font.size':9.2*scale,'axes.labelsize':8.8*scale,'xtick.labelsize':8.0*scale,'ytick.labelsize':8.0*scale,'axes.titlesize':9.2*scale,'axes.edgecolor':COLORS['gray'],'axes.linewidth':.65,'axes.labelcolor':COLORS['dark'],'text.color':COLORS['dark'],'xtick.color':COLORS['dark'],'ytick.color':COLORS['dark'],'figure.facecolor':'white','axes.facecolor':'white','savefig.facecolor':'white','pdf.fonttype':42,'ps.fonttype':42,'svg.fonttype':'none','axes.spines.top':False,'axes.spines.right':False,'axes.grid':False,'grid.color':COLORS['grid'],'grid.linewidth':.55,'legend.frameon':False})
